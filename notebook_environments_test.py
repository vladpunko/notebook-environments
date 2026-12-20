#!/usr/bin/env python

# -*- coding: utf-8 -*-

# Created by: Vladislav Punko <iam.vlad.punko@gmail.com>
# Created date: 2021-05-29

from __future__ import print_function, unicode_literals

import errno
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import unittest

from pyfakefs.fake_filesystem_unittest import TestCase

import notebook_environments

try:
    import unittest.mock as mock
except ImportError:
    import mock


# Write a kernel specification for a test environment.
def _write_kernel_specification(kernel_path, interpreter, language="python"):
    kernel_spec = {
        "argv": [
            interpreter,
        ],
        "language": language,
    }
    with io.open(
        os.path.join(kernel_path, "kernel.json"), mode="wt", encoding="utf-8"
    ) as stream_out:
        json.dump(kernel_spec, stream_out)


class _SysMock(object):
    def __init__(self):
        self.base_prefix = "/usr"

        # Set the main path to the location of a fake python interpreter.
        self.executable = os.path.join(self.base_prefix, "bin", "python3")

        # Use the standard system function to stop code execution.
        self.exit = sys.exit

        self.stderr = sys.stderr

    def activate(self):
        # Start a new python virtual environment and keep it running.
        self.prefix = "/root/.test"

    def deactivate(self):
        self.prefix = self.base_prefix

    def use_isolated_interpreter(self):
        # Simulate a tool installed in its own environment.
        self.prefix = "/root/tool"

        # Python from that environment runs the tool.
        self.executable = os.path.join(self.prefix, "bin", "python")


@mock.patch("notebook_environments.sys", new_callable=_SysMock)
class NotebookEnvironmentsTest(TestCase):
    data_path = "/root/kernels"

    # Set the list of fake python kernels.
    kernels_paths = [
        "/root/kernels/test1",
        "/root/kernels/test2",
        "/root/kernels/test3",
    ]

    link_path = "/root/link"

    # Set the main path to the location of a fake python interpreter.
    python_path = "/usr/bin/python3"

    def setUp(self):
        self.setUpPyfakefs()

        # Create an executable interpreter for the tests.
        self.fs.create_file(self.python_path, st_mode=stat.S_IXUSR)

        self.fs.create_dir(self.data_path)

        # Create isolated kernel directories for the tests.
        for kernel_path in sorted(self.kernels_paths):
            self.fs.create_dir(kernel_path)
            # Use the default interpreter for each test kernel.
            _write_kernel_specification(kernel_path, self.python_path)

    def tearDown(self):
        if os.path.exists(self.data_path):
            # Remove the fake kernel directories after each test.
            self.fs.remove_object(self.data_path)

    @mock.patch("notebook_environments.shutil.which")
    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "/other/env"}, clear=True
    )
    def test_get_python_uses_path_and_preserves_symlink(self, which_mock, sys_mock):
        # Keep the tool's interpreter separate from the shell interpreter.
        sys_mock.use_isolated_interpreter()

        executable = "/root/.test/bin/python"
        which_mock.return_value = executable

        # Set up a target interpreter through a symbolic link.
        self.fs.create_dir("/root/.test/bin")
        self.fs.create_symlink(executable, self.python_path)

        # Execute a function from the python package under test to run this case.
        target_executable = notebook_environments._get_python()

        # Check that the selected interpreter keeps its symlink path.
        self.assertEqual(target_executable, executable)

        # Check that the primary interpreter name is searched first.
        which_mock.assert_called_once_with("python")

    @mock.patch("notebook_environments.shutil.which")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_python_falls_back_to_python3(self, which_mock, sys_mock):
        sys_mock.deactivate()

        which_mock.side_effect = [None, "/usr/bin/python3"]

        # Execute a function from the python package under test to run this case.
        target_executable = notebook_environments._get_python()

        # Check that the fallback interpreter is selected.
        self.assertEqual(target_executable, "/usr/bin/python3")

        # Check the order of the interpreter names searched.
        self.assertEqual(
            which_mock.call_args_list, [mock.call("python"), mock.call("python3")]
        )

    @mock.patch("notebook_environments.shutil.which", return_value=None)
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_python_not_found(self, which_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        executable = notebook_environments._get_python()

        # Check that None is returned when no interpreter is found.
        self.assertIsNone(executable)

        # Check that both interpreter names were searched.
        self.assertEqual(
            which_mock.call_args_list, [mock.call("python"), mock.call("python3")]
        )

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_environment_path_detects_venv(self, sys_mock):
        sys_mock.deactivate()

        prefix = "/root/.test"
        # Set up the interpreter directory and environment marker.
        self.fs.create_dir(os.path.join(prefix, "bin"))
        self.fs.create_file(os.path.join(prefix, "pyvenv.cfg"))

        # Execute a function from the python package under test to run this case.
        environment = notebook_environments._get_environment_path(
            os.path.join(prefix, "bin", "python")
        )

        # Check that the environment root is returned for its executable.
        self.assertEqual(environment, prefix)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_environment_path_detects_conda(self, sys_mock):
        sys_mock.deactivate()

        prefix = "/root/conda"
        # Set up the interpreter directory and environment marker.
        self.fs.create_dir(os.path.join(prefix, "bin"))
        self.fs.create_dir(os.path.join(prefix, "conda-meta"))

        # Execute a function from the python package under test to run this case.
        environment = notebook_environments._get_environment_path(
            os.path.join(prefix, "bin", "python")
        )

        # Check that the environment root is returned for its executable.
        self.assertEqual(environment, prefix)

    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "/root/.test"}, clear=True
    )
    def test_get_environment_path_uses_selected_virtual_env(self, sys_mock):
        sys_mock.use_isolated_interpreter()

        # Check the shell environment even when its marker is unavailable.
        environment = notebook_environments._get_environment_path(
            "/root/.test/bin/python"
        )

        self.assertEqual(environment, "/root/.test")

    @mock.patch.dict(
        "notebook_environments.os.environ", {"CONDA_PREFIX": "/root/conda"}, clear=True
    )
    def test_get_environment_path_uses_selected_conda_prefix(self, sys_mock):
        sys_mock.use_isolated_interpreter()

        # Check the shell environment even when its marker is unavailable.
        environment = notebook_environments._get_environment_path(
            "/root/conda/bin/python"
        )

        self.assertEqual(environment, "/root/conda")

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_environment_path_uses_real_prefix(self, sys_mock):
        sys_mock.activate()

        # Keep the older environment indicator without a marker file.
        sys_mock.base_prefix = sys_mock.prefix
        sys_mock.real_prefix = "/usr"

        environment = notebook_environments._get_environment_path(
            "/root/.test/bin/python"
        )

        self.assertEqual(environment, "/root/.test")

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_environment_path_uses_running_base_prefix(self, sys_mock):
        sys_mock.activate()

        # Check the running interpreter's base prefix without a marker file.
        environment = notebook_environments._get_environment_path(
            "/root/.test/bin/python"
        )

        self.assertEqual(environment, "/root/.test")

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_environment_path_returns_none_without_markers(self, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        environment = notebook_environments._get_environment_path("/usr/bin/python3")

        # Check that a system interpreter is not treated as an environment.
        self.assertIsNone(environment)

    @mock.patch("notebook_environments.os.path.expanduser")
    @mock.patch.dict(
        "notebook_environments.os.environ",
        {
            "JUPYTER_DATA_DIR": "~/jupyter",
        },
        clear=True,
    )
    def test_get_data_path_with_custom_dir(self, expanduser_mock, sys_mock):
        sys_mock.deactivate()

        # Set a mock path as a user's home directory to run this case.
        expanduser_mock.side_effect = lambda path: path.replace("~", "/home/user")

        # Execute a function from the python package under test to run this case.
        kernels_path = notebook_environments._get_data_path("kernels")

        # Check the correctness of the returned path.
        self.assertEqual(kernels_path, "/home/user/jupyter/kernels")

        # Check the path passed to the expanduser function.
        expanduser_mock.assert_called_once_with("~/jupyter")

    @mock.patch("notebook_environments.platform")
    @mock.patch("notebook_environments.os.path.expanduser")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_data_path(self, expanduser_mock, platform_mock, sys_mock):
        sys_mock.deactivate()

        # Use a fake home directory for this test.
        expanduser_mock.side_effect = lambda path: path.replace("~", "/home/user")

        paths_spec = {
            "darwin": "/home/user/Library/Jupyter/kernels",
            "linux": "/home/user/.local/share/jupyter/kernels",
        }
        for os_name, kernels_path in paths_spec.items():
            # Select an operating system supported by the tool.
            platform_mock.system.return_value = os_name

            # Check the user directory selected for this operating system.
            self.assertEqual(
                notebook_environments._get_data_path("kernels"), kernels_path
            )

    @mock.patch("notebook_environments.platform")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_data_path_unsupported_platform(
        self, logger_mock, platform_mock, sys_mock
    ):
        sys_mock.deactivate()

        platform_mock.system.return_value = "windows"

        with self.assertRaises(SystemExit) as system_exit:
            # Run the function under test.
            notebook_environments._get_data_path("kernels")

        # Check the reported error message.
        logger_mock.error.assert_called_once_with(
            "This user's operating system isn't supported now."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True
    )
    def test_get_kernel_name(self, sys_mock):
        sys_mock.activate()

        expected_name = hashlib.sha256(
            os.path.realpath(sys_mock.prefix).encode()
        ).hexdigest()

        # Check that the kernel name is based on the active environment.
        self.assertEqual(notebook_environments._get_kernel_name(), expected_name)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_kernel_name_uses_target_prefix(self, sys_mock):
        sys_mock.activate()

        # Execute a function from the python package under test to run this case.
        kernel_name = notebook_environments._get_kernel_name("/projects/env")

        expected_name = hashlib.sha256(
            os.path.realpath("/projects/env").encode()
        ).hexdigest()

        # Check that the kernel name is based on the target environment.
        self.assertEqual(kernel_name, expected_name)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_list_kernels_in(self, sys_mock):
        sys_mock.deactivate()

        # Check that all kernel directories are listed.
        self.assertCountEqual(
            list(notebook_environments._list_kernels_in(self.data_path)),
            [
                notebook_environments._kernel_info(
                    os.path.basename(kernel_path), kernel_path
                )
                for kernel_path in sorted(self.kernels_paths)
            ],
        )

    @mock.patch("notebook_environments.os.listdir")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_list_kernels_in_missing_directory(
        self, logger_mock, listdir_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Raise an operating system exception to test a function fault tolerance.
        listdir_mock.side_effect = OSError(errno.ENOENT, "")

        # Execute a function from the python package under test to run this case.
        kernels = list(notebook_environments._list_kernels_in(""))

        # Check that no kernels are returned for a missing directory.
        self.assertEqual(kernels, [])

        # Check the warning that was sent from the function under test.
        logger_mock.warning.assert_called_once_with(
            "There are no python kernels in a determined path."
        )

    @mock.patch(
        "notebook_environments.os.listdir", side_effect=OSError(errno.EPERM, "")
    )
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_list_kernels_in_permission_error(self, listdir_mock, sys_mock):
        sys_mock.deactivate()

        # Check that permission errors are passed to the caller.
        with self.assertRaises(OSError) as error:
            list(notebook_environments._list_kernels_in(""))

        # Check that the original error reaches the caller.
        self.assertEqual(error.exception.errno, errno.EPERM)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_write_python_logos(self, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._write_python_logos(self.data_path)

        # Check that the small logo was written.
        self.assertTrue(os.path.isfile(os.path.join(self.data_path, "logo-32x32.png")))

        # Check that the large logo was written.
        self.assertTrue(os.path.isfile(os.path.join(self.data_path, "logo-64x64.png")))

    @mock.patch("notebook_environments.io.open", side_effect=OSError(errno.EPERM, ""))
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_write_python_logos_error(self, logger_mock, open_mock, sys_mock):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Run the function under test.
            notebook_environments._write_python_logos(self.data_path)

        # Check the reported error message.
        logger_mock.error.assert_called_once_with(
            "It's impossible to create python logos on the current machine."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments.subprocess.call", side_effect=[1, 0])
    @mock.patch("notebook_environments.subprocess.check_call")
    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True
    )
    def test_provide_required_packages(self, check_call_mock, call_mock, sys_mock):
        sys_mock.activate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._provide_required_packages(
            sys_mock.executable,
            sys_mock.prefix,
        )

        # Check installation arguments for the required module.
        self.assertEqual(
            check_call_mock.call_args[0][0],
            [
                sys_mock.executable,
                "-m",
                "pip",
                "install",
                "ipykernel",
            ],
        )

        # Check that installation does not use the shared user directory.
        self.assertEqual(check_call_mock.call_args[1]["env"]["PIP_USER"], "0")

    @mock.patch("notebook_environments.subprocess.call", side_effect=[1, 0])
    @mock.patch(
        "notebook_environments.subprocess.check_call",
        side_effect=subprocess.CalledProcessError(errno.EPERM, ""),
    )
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True
    )
    def test_provide_required_packages_installation_error(
        self, logger_mock, check_call_mock, call_mock, sys_mock
    ):
        sys_mock.activate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._provide_required_packages(
                sys_mock.executable,
                sys_mock.prefix,
            )

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "Unable to install required packages in the target environment.\n"
            "Update the package installation tools for that environment and try again."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments.subprocess.call", side_effect=[1, 0])
    @mock.patch("notebook_environments.subprocess.check_call")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_provide_required_packages_uses_target_conda_python(
        self, check_call_mock, call_mock, sys_mock
    ):
        # Keep the running interpreter separate from the target environment.
        sys_mock.deactivate()

        executable = "/root/conda/bin/python"
        prefix = "/root/conda"

        # Create the environment marker directory.
        self.fs.create_dir(os.path.join(prefix, "conda-meta"))

        # Execute a function from the python package under test to run this case.
        notebook_environments._provide_required_packages(executable, prefix)

        # Check that package installation uses the target interpreter.
        self.assertEqual(
            check_call_mock.call_args[0][0],
            [
                executable,
                "-m",
                "pip",
                "install",
                "ipykernel",
            ],
        )

        # Check that installation is allowed in the target environment.
        self.assertEqual(
            check_call_mock.call_args[1]["env"]["PIP_REQUIRE_VIRTUALENV"], "0"
        )

    @mock.patch("notebook_environments.subprocess.call", return_value=0)
    @mock.patch("notebook_environments.subprocess.check_call")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_provide_required_packages_when_already_available(
        self, check_call_mock, call_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._provide_required_packages(
            sys_mock.executable, sys_mock.prefix
        )

        # Check that the target interpreter is used to find the required module.
        self.assertEqual(
            call_mock.call_args[0][0],
            [
                sys_mock.executable,
                "-c",
                "__import__('ipykernel')",
            ],
        )

        # Check that an available module is not installed again.
        self.assertFalse(check_call_mock.called)

    @mock.patch("notebook_environments.shutil.which", return_value="/usr/bin/uv")
    @mock.patch("notebook_environments.subprocess.call", side_effect=[1, 1])
    @mock.patch("notebook_environments.subprocess.check_call")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_provide_required_packages_without_default_installer(
        self, check_call_mock, call_mock, which_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._provide_required_packages(
            sys_mock.executable, sys_mock.prefix
        )

        # Check that the fallback installer targets the selected interpreter.
        self.assertEqual(
            check_call_mock.call_args[0][0],
            [
                "/usr/bin/uv",
                "pip",
                "install",
                "--python",
                sys_mock.executable,
                "ipykernel",
            ],
        )

    @mock.patch("notebook_environments.shutil.which", return_value=None)
    @mock.patch("notebook_environments.subprocess.call", side_effect=[1, 1])
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_provide_required_packages_without_installer(
        self, logger_mock, call_mock, which_mock, sys_mock
    ):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._provide_required_packages(
                sys_mock.executable, sys_mock.prefix
            )

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "No package installer was found for the target environment.\n"
            "Install the required packages using your preferred package manager.\n"
            "python -m pip install ipykernel"
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True
    )
    def test_write_kernel_specification(self, sys_mock):
        sys_mock.activate()

        kernel_spec = {
            "argv": [
                sys_mock.executable,
                "-m",
                "ipykernel_launcher",
                "-f",
                "{connection_file!s}",
            ],
            "display_name": "{0!s} --> {1!s}".format(
                sys_mock.prefix,
                os.path.basename(sys_mock.prefix),
            ),
            # Run code cells with the selected interpreter.
            "language": "python",
        }
        kernel_spec_path = os.path.join(self.data_path, "kernel.json")

        # Execute a function from the python package under test to run this case.
        notebook_environments._write_kernel_specification(
            self.data_path,
            sys_mock.executable,
            sys_mock.prefix,
        )

        # Check that the specification file was created.
        self.assertTrue(os.path.isfile(kernel_spec_path))

        with io.open(kernel_spec_path, mode="rt", encoding="utf-8") as stream_in:
            # Check the installed kernel settings.
            self.assertEqual(json.load(stream_in), kernel_spec)

    @mock.patch("notebook_environments.io.open", side_effect=OSError(errno.EPERM, ""))
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_write_kernel_specification_error(self, logger_mock, open_mock, sys_mock):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Run the function under test.
            notebook_environments._write_kernel_specification(
                self.data_path, sys_mock.executable, sys_mock.prefix
            )

        # Check the reported error message.
        logger_mock.error.assert_called_once_with(
            "It's impossible to create a new specification on the current machine."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_write_kernel_specification_uses_target_python(self, sys_mock):
        sys_mock.deactivate()

        executable = "/root/.test/bin/python"
        prefix = "/root/.test"
        kernel_spec_path = os.path.join(self.data_path, "kernel.json")

        # Execute a function from the python package under test to run this case.
        notebook_environments._write_kernel_specification(
            self.data_path, executable, prefix
        )

        with io.open(kernel_spec_path, mode="rt", encoding="utf-8") as stream_in:
            kernel_spec = json.load(stream_in)

        # Check that the kernel starts with the target interpreter.
        self.assertEqual(kernel_spec["argv"][0], executable)

        # Check that the target path and environment name are shown.
        self.assertEqual(kernel_spec["display_name"], "/root/.test --> .test")

    @mock.patch("notebook_environments.os.makedirs")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_create_dir(self, makedirs_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._create_dir(self.data_path)

        # Check that the selected directory is created.
        makedirs_mock.assert_called_once_with(self.data_path)

    @mock.patch(
        "notebook_environments.os.makedirs", side_effect=OSError(errno.EEXIST, "")
    )
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_create_dir_when_already_exists(self, makedirs_mock, sys_mock):
        sys_mock.deactivate()

        # Check that an existing directory does not stop registration.
        notebook_environments._create_dir(self.data_path)

        # Check that creation was attempted for the selected directory.
        makedirs_mock.assert_called_once_with(self.data_path)

    @mock.patch(
        "notebook_environments.os.makedirs", side_effect=OSError(errno.EPERM, "")
    )
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_create_dir_error(self, logger_mock, makedirs_mock, sys_mock):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._create_dir(self.data_path)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "It's impossible to create a new directory on the current machine."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments.shutil.rmtree")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_dir(self, rmtree_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_dir(self.data_path)

        # Check that the selected directory is removed.
        rmtree_mock.assert_called_once_with(self.data_path)

    @mock.patch(
        "notebook_environments.shutil.rmtree", side_effect=OSError(errno.EPERM, "")
    )
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_dir_error(self, logger_mock, rmtree_mock, sys_mock):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._remove_dir(self.data_path)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "It's impossible to remove a directory from the current machine."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_dir_symlink(self, sys_mock):
        sys_mock.deactivate()

        # Create a link to a kernel directory.
        self.fs.create_symlink(self.link_path, self.data_path)

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_dir(self.link_path)

        # Check that the link was removed without deleting its target.
        self.assertFalse(os.path.lexists(self.link_path))
        self.assertTrue(os.path.isdir(self.data_path))

    @mock.patch("notebook_environments._create_dir")
    @mock.patch("notebook_environments._provide_required_packages")
    @mock.patch("notebook_environments._write_kernel_specification")
    @mock.patch("notebook_environments._write_python_logos")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_create_new_kernel(
        self,
        get_data_path_mock,
        write_python_logos_mock,
        write_kernel_specification_mock,
        provide_required_packages_mock,
        create_dir_mock,
        sys_mock,
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        get_data_path_mock.return_value = kernel_path

        # Execute a function from the python package under test to run this case.
        notebook_environments._create_new_kernel(
            "test",
            sys_mock.executable,
            sys_mock.prefix,
        )

        # Check that the selected kernel name determines its directory.
        get_data_path_mock.assert_called_once_with("kernels", "test")

        # Check that packages are installed in the selected environment.
        provide_required_packages_mock.assert_called_once_with(
            sys_mock.executable, sys_mock.prefix
        )

        # Check that the specification and logos use the same directory.
        create_dir_mock.assert_called_once_with(kernel_path)
        write_kernel_specification_mock.assert_called_once_with(
            kernel_path, sys_mock.executable, sys_mock.prefix
        )
        write_python_logos_mock.assert_called_once_with(kernel_path)

    @mock.patch("notebook_environments._logger")
    @mock.patch(
        "notebook_environments.shutil.which", return_value="/root/.test/bin/python"
    )
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "/root/.test"}, clear=True
    )
    def test_add_active_environment(
        self,
        create_new_kernel_mock,
        which_mock,
        logger_mock,
        sys_mock,
    ):
        # Keep the running interpreter separate from the target environment.
        sys_mock.use_isolated_interpreter()

        # Set up the environment selected by the shell.
        self.fs.create_file("/root/.test/bin/python", st_mode=stat.S_IXUSR)
        self.fs.create_file("/root/.test/pyvenv.cfg")

        # Execute a function from the python package under test to run this case.
        notebook_environments.add_active_environment()

        # Check that the selected interpreter came from the shell.
        which_mock.assert_called_once_with("python")

        expected_kernel_name = hashlib.sha256(
            os.path.realpath("/root/.test").encode()
        ).hexdigest()

        # Check that registration receives the target kernel name and interpreter.
        create_new_kernel_mock.assert_called_once_with(
            expected_kernel_name,
            "/root/.test/bin/python",
            "/root/.test",
        )

        # Check the message sent after adding the kernel.
        logger_mock.info.assert_any_call(
            "Successfully added a new kernel for environment: %s", ".test"
        )

        # Check the environment path sent after adding the kernel.
        logger_mock.info.assert_any_call("Environment path: %s", "/root/.test")

    @mock.patch("notebook_environments._get_python", return_value=None)
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_add_without_interpreter(
        self,
        logger_mock,
        create_new_kernel_mock,
        get_python_mock,
        sys_mock,
    ):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.add_active_environment()

        # Check for correctness execution of the current function.
        self.assertFalse(create_new_kernel_mock.called)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "Python interpreter could not be found for the current shell environment."
        )

        # Check that the reason is logged before the user-facing error.
        logger_mock.assert_has_calls(
            [
                mock.call.debug(
                    "Executable lookup returned no interpreter for the current shell."
                ),
                mock.call.error(
                    "Python interpreter could not be found for the "
                    "current shell environment."
                ),
            ]
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch(
        "notebook_environments.shutil.which", side_effect=[None, "/usr/bin/python3"]
    )
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_add_without_active_environment(
        self,
        logger_mock,
        create_new_kernel_mock,
        which_mock,
        sys_mock,
    ):
        sys_mock.use_isolated_interpreter()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.add_active_environment()

        # Check that registration is skipped without a target environment.
        self.assertFalse(create_new_kernel_mock.called)

        # Check that the interpreter was resolved from the shell.
        self.assertEqual(
            which_mock.call_args_list, [mock.call("python"), mock.call("python3")]
        )

        # Check the error message for a system interpreter.
        logger_mock.error.assert_called_once_with(
            "Python interpreter does not belong to any supported environment."
        )

        # Check that the interpreter path is logged before the error.
        logger_mock.assert_has_calls(
            [
                mock.call.debug(
                    "No supported environment marker was found for interpreter: %s",
                    "/usr/bin/python3",
                ),
                mock.call.error(
                    "Python interpreter does not belong to any supported environment."
                ),
            ]
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch(
        "notebook_environments._get_environment_path", return_value="/root/.test"
    )
    @mock.patch(
        "notebook_environments._get_python", return_value="/root/.test/bin/python"
    )
    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "/root/.test"}, clear=True
    )
    def test_remove_active_environment(
        self,
        get_data_path_mock,
        logger_mock,
        get_python_mock,
        get_environment_path_mock,
        sys_mock,
    ):
        # Keep the running interpreter separate from the target environment.
        sys_mock.use_isolated_interpreter()

        get_data_path_mock.return_value = self.kernels_paths[0]

        # Execute a function from the python package under test to run this case.
        notebook_environments.remove_active_environment()

        # Check that removal targets the environment selected from the shell.
        get_environment_path_mock.assert_called_once_with("/root/.test/bin/python")
        get_data_path_mock.assert_called_once_with(
            "kernels", notebook_environments._get_kernel_name("/root/.test")
        )

        # Check that the selected kernel directory was removed.
        self.assertFalse(os.path.exists(self.kernels_paths[0]))

        # Check the message sent after removing the kernel.
        logger_mock.info.assert_called_once_with(
            "Successfully removed the kernel for the active environment: %s", ".test"
        )

    @mock.patch("notebook_environments._get_python", return_value=None)
    @mock.patch("notebook_environments._remove_dir")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_without_interpreter(
        self, logger_mock, remove_dir_mock, get_python_mock, sys_mock
    ):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.remove_active_environment()

        # Check for correctness execution of the current function.
        self.assertFalse(remove_dir_mock.called)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "Python interpreter could not be found for the current shell environment."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_purge_broken_kernels(self, get_data_path_mock, logger_mock, sys_mock):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path

        # Keep a kernel for another language to check what the purge preserves.
        other_kernel_path = self.kernels_paths[0]
        # Write its interpreter and language to the kernel specification.
        _write_kernel_specification(
            other_kernel_path, interpreter=self.python_path, language="r"
        )

        # Remove a fake python interpreter from the current machine.
        self.fs.remove_object(sys_mock.executable)

        # Execute a function from the python package under test to run this case.
        notebook_environments.purge_broken_kernels()

        # Check that only python kernels were removed.
        self.assertEqual(
            os.listdir(self.data_path), [os.path.basename(other_kernel_path)]
        )

        # Check the messages sent after removing broken kernels.
        logger_mock.info.assert_any_call(
            "Successfully removed broken kernels from the user directory."
        )
        logger_mock.info.assert_any_call(
            "Total removed: %d", len(self.kernels_paths) - 1
        )

    @mock.patch("notebook_environments._list_kernels_in")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_purge_broken_kernels_error(
        self, logger_mock, list_kernels_in_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Raise an operating system exception to test a function fault tolerance.
        list_kernels_in_mock.side_effect = OSError(errno.EPERM, "")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.purge_broken_kernels()

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "It's impossible to find and remove broken python kernels."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_broken_python_kernel_with_unknown_language(
        self, remove_dir_mock, sys_mock
    ):
        sys_mock.deactivate()

        with mock.patch("notebook_environments.io.open") as open_mock:
            # Raise an operating system exception to test a function fault tolerance.
            open_mock.side_effect = OSError(errno.EPERM, "")

            # Execute a function from the python package under test to run this case.
            notebook_environments._remove_broken_python_kernel(self.kernels_paths[0])

            # Keep kernels whose language cannot be determined.
            self.assertFalse(remove_dir_mock.called)

    @mock.patch("notebook_environments.shutil.which", return_value="/usr/bin/python3")
    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_broken_python_kernel_with_interpreter_name(
        self, remove_dir_mock, which_mock, sys_mock
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        # Set an interpreter name in the kernel specification.
        _write_kernel_specification(kernel_path, interpreter="python3")

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_broken_python_kernel(kernel_path)

        # Check that the interpreter name is resolved.
        which_mock.assert_called_once_with("python3")

        # Check that a working kernel is preserved.
        self.assertFalse(remove_dir_mock.called)

    @mock.patch("notebook_environments.shutil.which", return_value=None)
    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_broken_python_kernel_with_missing_interpreter(
        self, remove_dir_mock, which_mock, sys_mock
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        # Set a missing interpreter name in the kernel specification.
        _write_kernel_specification(kernel_path, interpreter="missing")

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_broken_python_kernel(kernel_path)

        # Check that the interpreter name is searched.
        which_mock.assert_called_once_with("missing")

        # Check that a kernel with a missing interpreter is removed.
        remove_dir_mock.assert_called_once_with(kernel_path)

    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_broken_python_kernel_with_invalid_interpreter(
        self, remove_dir_mock, sys_mock
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        # Set an invalid interpreter value in the kernel specification.
        _write_kernel_specification(kernel_path, interpreter=None)

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_broken_python_kernel(kernel_path)

        # Check that a kernel with an invalid interpreter is removed.
        remove_dir_mock.assert_called_once_with(kernel_path)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_show_kernels(self, get_data_path_mock, logger_mock, sys_mock):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path

        # Keep a broken kernel for another language outside the listing.
        _write_kernel_specification(
            self.kernels_paths[0], interpreter="/missing", language="r"
        )

        self.fs.remove_object(self.kernels_paths[1])

        interpreter = "/root/.virtualenvs/test/bin/python"
        # Create an executable interpreter for the target environment.
        self.fs.create_file(interpreter, st_mode=stat.S_IXUSR)
        # Associate the kernel with the target environment.
        _write_kernel_specification(self.kernels_paths[2], interpreter)

        # Capture the kernel information printed for the user.
        with mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            notebook_environments.show_kernels()

        # Check the environment name and interpreter in the output.
        expected_output = "kernel {0!r} with python: {1!s}\n".format(
            "test", interpreter
        )
        self.assertEqual(stdout.getvalue(), expected_output)

        # Check that a working kernel is not reported as broken.
        self.assertFalse(logger_mock.error.called)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_show_kernels_marks_missing_interpreter(
        self, get_data_path_mock, logger_mock, sys_mock
    ):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path
        self.fs.remove_object(self.kernels_paths[0])
        self.fs.remove_object(self.kernels_paths[1])

        interpreter = "/root/.virtualenvs/test/bin/python"
        # Keep the missing interpreter path in the kernel specification.
        _write_kernel_specification(self.kernels_paths[2], interpreter)

        # Capture the kernel information printed for the user.
        with mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            notebook_environments.show_kernels()

        # Check that a broken kernel is omitted from standard output.
        self.assertEqual(stdout.getvalue(), "")

        # Check the error reported for the broken environment interpreter.
        logger_mock.error.assert_called_once_with(
            "broken kernel %r with python: %s",
            "test",
            interpreter,
        )

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_show_kernels_with_invalid_specification(
        self, get_data_path_mock, logger_mock, sys_mock
    ):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path
        self.fs.remove_object(self.kernels_paths[0])
        self.fs.remove_object(self.kernels_paths[1])

        # Write invalid text to the kernel specification.
        kernel_path = self.kernels_paths[2]
        with io.open(os.path.join(kernel_path, "kernel.json"), mode="wb") as stream_out:
            stream_out.write(b"\xff")

        # Check that an invalid specification is not treated as a python kernel.
        with mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            notebook_environments.show_kernels()

        # Check that the invalid specification produces no output.
        self.assertEqual(stdout.getvalue(), "")

        # Check that the invalid specification is not reported as broken.
        self.assertFalse(logger_mock.error.called)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_show_kernels_without_directory(
        self, get_data_path_mock, logger_mock, sys_mock
    ):
        sys_mock.deactivate()

        get_data_path_mock.return_value = "/missing"

        # Capture the output when no kernels directory is available.
        with mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            notebook_environments.show_kernels()

        # Check that no kernel information is printed.
        self.assertEqual(stdout.getvalue(), "")

        # Check that a missing directory is not reported as an error.
        self.assertFalse(logger_mock.error.called)

    @mock.patch("notebook_environments._list_kernels_in")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_show_kernels_error(self, logger_mock, list_kernels_in_mock, sys_mock):
        sys_mock.deactivate()

        # Raise an operating system exception to test a function fault tolerance.
        list_kernels_in_mock.side_effect = OSError(errno.EPERM, "")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.show_kernels()

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "It's impossible to show python kernels on the working notebook server."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch("notebook_environments._get_python", return_value="/usr/bin/python3")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_initialize_new_notebook_environment(
        self,
        get_python_mock,
        get_data_path_mock,
        create_new_kernel_mock,
        logger_mock,
        sys_mock,
    ):
        # Keep the tool's interpreter separate from the shell interpreter.
        sys_mock.use_isolated_interpreter()

        get_data_path_mock.return_value = self.data_path

        # Set up kernels for three different languages.
        for kernel_path, language in zip(self.kernels_paths, ("python", "r", "julia")):
            _write_kernel_specification(
                kernel_path, self.python_path, language=language
            )

        # Execute a function from the python package under test to run this case.
        notebook_environments.initialize_new_notebook_environment()

        # Check that the matching kernel is removed.
        self.assertFalse(os.path.exists(self.kernels_paths[0]))

        # Check that a kernel for another language is preserved.
        self.assertTrue(os.path.isdir(self.kernels_paths[1]))

        # Check that the third kernel is preserved.
        self.assertTrue(os.path.isdir(self.kernels_paths[2]))

        # Check that the shell interpreter is registered instead of the tool's.
        get_python_mock.assert_called_once_with()
        create_new_kernel_mock.assert_called_once_with(
            notebook_environments._get_kernel_name("/usr"),
            "/usr/bin/python3",
            "/usr",
        )

        # Check the message sent after initializing the user kernel directory.
        logger_mock.info.assert_called_once_with(
            "Successfully initialized the user kernel directory."
        )

    @mock.patch("notebook_environments._logger")
    @mock.patch(
        "notebook_environments._get_python", return_value="/root/.test/bin/python"
    )
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_initialize_new_notebook_environment_with_virtual_env(
        self, get_python_mock, logger_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Mark the shell interpreter as belonging to an environment.
        self.fs.create_file("/root/.test/pyvenv.cfg")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.initialize_new_notebook_environment()

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_once_with(
            "This action is blocked because a specific python environment is active."
        )

        # Check that the active environment is logged before the error.
        logger_mock.assert_has_calls(
            [
                mock.call.debug("Active virtual environment: %s", "/root/.test"),
                mock.call.error(
                    "This action is blocked because a specific python "
                    "environment is active."
                ),
            ]
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

        # Check that validation stopped before removing kernels.
        self.assertTrue(os.path.isdir(self.kernels_paths[0]))

    @mock.patch("notebook_environments._logger")
    @mock.patch(
        "notebook_environments._get_python", return_value="/root/conda/bin/python"
    )
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_initialize_new_notebook_environment_with_conda_environment(
        self, get_python_mock, logger_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Mark the shell interpreter as belonging to an environment.
        self.fs.create_dir("/root/conda/conda-meta")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.initialize_new_notebook_environment()

        # Check that the active environment path is reported.
        logger_mock.debug.assert_called_once_with(
            "Active virtual environment: %s", "/root/conda"
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch("notebook_environments._get_python", return_value="/usr/bin/python3")
    @mock.patch.dict(
        "notebook_environments.os.environ", {"VIRTUAL_ENV": "/root/tool"}, clear=True
    )
    def test_initialize_new_notebook_environment_ignores_tool_environment(
        self, get_python_mock, get_data_path_mock, create_new_kernel_mock, sys_mock
    ):
        sys_mock.use_isolated_interpreter()

        get_data_path_mock.return_value = self.data_path

        # Initialize with a system interpreter selected by the shell.
        notebook_environments.initialize_new_notebook_environment()

        # Check that the tool's environment was not registered as a kernel.
        create_new_kernel_mock.assert_called_once_with(
            notebook_environments._get_kernel_name("/usr"), "/usr/bin/python3", "/usr"
        )

    @mock.patch("notebook_environments._get_python", return_value=None)
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_initialize_new_notebook_environment_without_interpreter(
        self, logger_mock, get_python_mock, sys_mock
    ):
        sys_mock.activate()

        with self.assertRaises(SystemExit) as system_exit:
            # Stop before removing kernels when the shell has no interpreter.
            notebook_environments.initialize_new_notebook_environment()

        # Check that the missing interpreter is reported.
        logger_mock.error.assert_called_once_with(
            "Python interpreter could not be found for the current shell environment."
        )

        # Check that validation stopped before removing kernels.
        self.assertTrue(os.path.isdir(self.kernels_paths[0]))

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)


if __name__ == "__main__":
    unittest.main()
