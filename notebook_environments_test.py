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

import six
from pyfakefs.fake_filesystem_unittest import TestCase

import notebook_environments

try:
    import unittest.mock as mock
except ImportError:
    import mock


class SysMock(object):
    def __init__(self):
        self.base_prefix = "/usr/bin"

        # Set the main path to the location of a fake python interpreter.
        self.executable = os.path.join(self.base_prefix, "python3")

        self.version_info = (3, 8, 3)

        # Use the standard system function to stop code execution.
        self.exit = sys.exit

        self.stdout = sys.stdout
        self.stderr = sys.stderr

    def activate(self):
        # Start a new python virtual environment and keep it running.
        self.prefix = "/root/.test"

    def deactivate(self):
        self.prefix = self.base_prefix


@mock.patch("notebook_environments.sys", new_callable=SysMock)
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

        # The provided path to python interpreter is to exist and be accessible to an active user.
        self.fs.create_file(self.python_path, st_mode=stat.S_IXUSR)

        self.fs.create_dir(self.data_path)

        # Create fake python kernels to run tests without damage to the current operating system.
        for kernel_path in sorted(self.kernels_paths):
            self.fs.create_dir(kernel_path)

            with io.open(os.path.join(kernel_path, "kernel.json"), mode="wt") as stream_out:
                kernel_spec = {
                    "argv": [
                        self.python_path,
                    ],
                }

                # Create a new kernel specification on the current machine.
                json.dump(kernel_spec, stream_out)

    def tearDown(self):
        if os.path.exists(self.data_path):
            # Remove all the fake python kernels after the each test case from the current machine.
            self.fs.remove_object(self.data_path)

    def _assertCountEqual(self, *args, **kwargs):
        # An unordered sequence comparison asserting that the same elements.
        return six.assertCountEqual(self, *args, **kwargs)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_virtual_environment_active(self, sys_mock):
        sys_mock.activate()

        # Check the current state of an active virtual environment for the working python.
        self.assertTrue(notebook_environments._in_virtual_environment())

    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_virtual_environment_active_from_variables(self, sys_mock):
        sys_mock.deactivate()

        # Check the current state of an active virtual environment for the working python.
        self.assertTrue(notebook_environments._in_virtual_environment())

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_virtual_environment_not_active(self, sys_mock):
        sys_mock.deactivate()

        # Check the current state of an active virtual environment for the working python.
        self.assertFalse(notebook_environments._in_virtual_environment())

    @mock.patch("notebook_environments.shutil.which")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "/other/env"}, clear=True)
    def test_get_python_uses_path_and_preserves_symlink(self, which_mock, sys_mock):
        sys_mock.deactivate()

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
        self.assertEqual(which_mock.call_args_list, [mock.call("python"), mock.call("python3")])

    @mock.patch("notebook_environments.shutil.which", return_value=None)
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_python_not_found(self, which_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        executable = notebook_environments._get_python()

        # Check that None is returned when no interpreter is found.
        self.assertIsNone(executable)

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

        prefix = "/root/conda-env"
        # Set up the interpreter directory and environment marker.
        self.fs.create_dir(os.path.join(prefix, "bin"))
        self.fs.create_dir(os.path.join(prefix, "conda-meta"))

        # Execute a function from the python package under test to run this case.
        environment = notebook_environments._get_environment_path(
            os.path.join(prefix, "bin", "python")
        )

        # Check that the environment root is returned for its executable.
        self.assertEqual(environment, prefix)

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
        expanduser_mock.assert_called_with("~/jupyter")

    @mock.patch("notebook_environments.platform")
    @mock.patch("notebook_environments.os.path.expanduser")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_get_data_path(self, logger_mock, expanduser_mock, platform_mock, sys_mock):
        sys_mock.activate()

        # Set a mock path as a user's home directory on the current machine to run this case.
        expanduser_mock.side_effect = lambda path: path.replace("~", "/home/user")

        paths_spec = {
            "darwin": "/home/user/Library/Jupyter/kernels",
            "linux": "/home/user/.local/share/jupyter/kernels",
            "windows": "",
            "": "",
        }
        for os_name, kernels_path in paths_spec.items():
            # Change the name of the current operating system to a new fake name.
            platform_mock.system.return_value = os_name

            if kernels_path:
                self.assertEqual(notebook_environments._get_data_path("kernels"), kernels_path)
            else:
                with self.assertRaises(SystemExit) as system_exit:
                    # Execute a function from the python package under test to run this case.
                    notebook_environments._get_data_path()

                # Check the received error message that was sent from the function under test.
                logger_mock.error.assert_called_with(
                    "This user's operating system isn't supported now."
                )

                # Check the received exit status code from the function under test.
                self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_get_kernel_name(self, sys_mock):
        sys_mock.activate()

        expected_name = hashlib.sha256(os.path.realpath(sys_mock.prefix).encode()).hexdigest()

        # Check that the kernel name is based on the active environment.
        self.assertEqual(notebook_environments._get_kernel_name(), expected_name)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_get_kernel_name_uses_target_prefix(self, sys_mock):
        sys_mock.activate()

        # Execute a function from the python package under test to run this case.
        kernel_name = notebook_environments._get_kernel_name("/projects/target-env")

        expected_name = hashlib.sha256(
            os.path.realpath("/projects/target-env").encode()
        ).hexdigest()

        # Check that the kernel name is based on the target environment.
        self.assertEqual(kernel_name, expected_name)

    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_list_kernels_in(self, sys_mock):
        sys_mock.deactivate()

        self._assertCountEqual(  # for python2 and python3
            list(notebook_environments._list_kernels_in(self.data_path)),
            [
                notebook_environments._kernel_info(os.path.basename(kernel_path), kernel_path)
                # Generate information about the location of the kernels on the current machine.
                for kernel_path in sorted(self.kernels_paths)
            ],
        )

    @mock.patch("notebook_environments.os.listdir")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_list_kernels_in_error(self, logger_mock, listdir_mock, sys_mock):
        sys_mock.deactivate()

        # Raise an operating system exception to test a function fault tolerance.
        listdir_mock.side_effect = OSError(errno.ENOENT, "")

        # Execute a function from the python package under test to run this case.
        kernels = list(notebook_environments._list_kernels_in(""))

        # Check that no kernels are returned for a missing directory.
        self.assertEqual(kernels, [])

        # Check the warning that was sent from the function under test.
        logger_mock.warning.assert_called_with("There are no python kernels in a determined path.")

        # Raise an operating system exception to test a function fault tolerance.
        listdir_mock.side_effect = OSError(errno.EPERM, "")

        with self.assertRaises(OSError):
            # Execute a function from the python package under test to run this case.
            list(notebook_environments._list_kernels_in(""))

    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_write_python_logos(self, logger_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._write_python_logos(self.data_path)

        self.assertTrue(os.path.isfile(os.path.join(self.data_path, "logo-32x32.png")))
        self.assertTrue(os.path.isfile(os.path.join(self.data_path, "logo-64x64.png")))

        with mock.patch("notebook_environments.io.open") as open_mock:
            # Raise an operating system exception to test a function fault tolerance.
            open_mock.side_effect = OSError(errno.EPERM, "")

            with self.assertRaises(SystemExit) as system_exit:
                # Execute a function from the python package under test to run this case.
                notebook_environments._write_python_logos(self.data_path)

            # Check the received error message that was sent from the function under test.
            logger_mock.error.assert_called_with(
                "It's impossible to create python logos on the current machine."
            )

            # Check the received exit status code from the function under test.
            self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments.subprocess.call", side_effect=[1, 0, 1, 0])
    @mock.patch("notebook_environments.subprocess.check_call")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_provide_required_packages(self, logger_mock, check_call_mock, call_mock, sys_mock):
        sys_mock.activate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._provide_required_packages(
            sys_mock.executable,
            sys_mock.prefix,
        )

        self.assertEqual(
            check_call_mock.call_args[0][0],
            # Check installation arguments for the required python package.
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

        # Raise an installation exception of required packages for error testing.
        check_call_mock.side_effect = subprocess.CalledProcessError(errno.EPERM, "", "")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._provide_required_packages(
                sys_mock.executable,
                sys_mock.prefix,
            )

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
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

        executable = "/root/conda-env/bin/python"
        prefix = "/root/conda-env"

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
        self.assertEqual(check_call_mock.call_args[1]["env"]["PIP_REQUIRE_VIRTUALENV"], "0")

    @mock.patch("notebook_environments.subprocess.call", return_value=0)
    @mock.patch("notebook_environments.subprocess.check_call")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_provide_required_packages_when_already_available(
        self, check_call_mock, call_mock, sys_mock
    ):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._provide_required_packages(sys_mock.executable, sys_mock.prefix)

        # Check that the target interpreter is used to find the required module.
        self.assertEqual(
            call_mock.call_args[0][0],
            [
                sys_mock.executable,
                "-c",
                "import ipykernel",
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
        notebook_environments._provide_required_packages(sys_mock.executable, sys_mock.prefix)

        # Check that the fallback installer targets the selected interpreter.
        self.assertEqual(
            check_call_mock.call_args[0][0],
            ["/usr/bin/uv", "pip", "install", "--python", sys_mock.executable, "ipykernel"],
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
            notebook_environments._provide_required_packages(sys_mock.executable, sys_mock.prefix)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
            "No package installer was found for the target environment.\n"
            "Install the required packages using your preferred package manager.\n"
            "python -m pip install ipykernel"
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_write_kernel_specification(self, logger_mock, sys_mock):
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
            # Set the main interpreter to run python code cells on the working notebook server.
            "language": "python",
        }
        kernel_spec_path = os.path.join(self.data_path, "kernel.json")

        # Execute a function from the python package under test to run this case.
        notebook_environments._write_kernel_specification(
            self.data_path,
            sys_mock.executable,
            sys_mock.prefix,
        )

        self.assertTrue(os.path.exists(kernel_spec_path) and os.path.isfile(kernel_spec_path))

        with io.open(kernel_spec_path, mode="rt", encoding="utf-8") as stream_in:
            # Check the correctness of the current settings for the installed kernel system.
            self.assertEqual(json.load(stream_in), kernel_spec)

        with mock.patch("notebook_environments.io.open") as open_mock:
            # Raise an operating system exception to test a function fault tolerance.
            open_mock.side_effect = OSError(errno.EPERM, "")

            with self.assertRaises(SystemExit) as system_exit:
                # Execute a function from the python package under test to run this case.
                notebook_environments._write_kernel_specification(
                    self.data_path,
                    sys_mock.executable,
                    sys_mock.prefix,
                )

            # Check the received error message that was sent from the function under test.
            logger_mock.error.assert_called_with(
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
        notebook_environments._write_kernel_specification(self.data_path, executable, prefix)

        with io.open(kernel_spec_path, mode="rt", encoding="utf-8") as stream_in:
            kernel_spec = json.load(stream_in)

        # Check that the kernel starts with the target interpreter.
        self.assertEqual(kernel_spec["argv"][0], executable)

        # Check that the target path and environment name are shown.
        self.assertEqual(kernel_spec["display_name"], "/root/.test --> .test")

    @mock.patch("notebook_environments.os.makedirs")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_create_dir(self, logger_mock, makedirs_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._create_dir(self.data_path)

        # Check the correctness of the passed arguments to a function.
        makedirs_mock.assert_called_with(self.data_path)

        # Raise an operating system exception to test a function fault tolerance.
        makedirs_mock.side_effect = OSError(errno.EEXIST, "")
        notebook_environments._create_dir(self.data_path)

        makedirs_mock.side_effect = OSError(errno.EPERM, "")
        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._create_dir(self.data_path)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
            "It's impossible to create a new directory on the current machine."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments.shutil.rmtree")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_dir(self, logger_mock, rmtree_mock, sys_mock):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_dir(self.data_path)

        # Check the correctness of the passed arguments to a function.
        rmtree_mock.assert_called_with(self.data_path)

        # Raise an operating system exception to test a function fault tolerance.
        rmtree_mock.side_effect = OSError(errno.EPERM, "")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments._remove_dir(self.data_path)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
            "It's impossible to remove a directory from the current machine."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

        self.fs.create_symlink(self.link_path, self.data_path)

        # Execute a function from the python package under test to run this case.
        notebook_environments._remove_dir(self.link_path)

        self.assertFalse(os.path.exists(self.link_path))

    @mock.patch("notebook_environments._create_dir")
    @mock.patch("notebook_environments._provide_required_packages")
    @mock.patch("notebook_environments._write_kernel_specification")
    @mock.patch("notebook_environments._write_python_logos")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_create_new_kernel(
        self,
        write_python_logos_mock,
        write_kernel_specification_mock,
        provide_required_packages_mock,
        create_dir_mock,
        sys_mock,
    ):
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments._create_new_kernel(
            "python3",
            sys_mock.executable,
            sys_mock.prefix,
        )

        self.assertTrue(create_dir_mock.called)
        self.assertTrue(provide_required_packages_mock.called)
        self.assertTrue(write_kernel_specification_mock.called)
        self.assertTrue(write_python_logos_mock.called)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_environment_path", return_value="/root/.test")
    @mock.patch("notebook_environments._get_python", return_value="/root/.test/bin/python")
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_add_active_environment(
        self,
        create_new_kernel_mock,
        get_python_mock,
        get_environment_path_mock,
        logger_mock,
        sys_mock,
    ):
        # Keep the running interpreter separate from the target environment.
        sys_mock.deactivate()

        # Execute a function from the python package under test to run this case.
        notebook_environments.add_active_environment()

        expected_kernel_name = hashlib.sha256(os.path.realpath("/root/.test").encode()).hexdigest()

        # Check that registration receives the target kernel name and interpreter.
        create_new_kernel_mock.assert_called_with(
            expected_kernel_name,
            "/root/.test/bin/python",
            "/root/.test",
        )

        # Check the message sent after adding the kernel.
        logger_mock.info.assert_any_call(
            "Successfully added a new kernel for environment: %s",
            ".test",
        )

        # Check the path sent after adding the kernel.
        logger_mock.info.assert_any_call("Kernel path: %s", "/root/.test")

    @mock.patch("notebook_environments._get_python", return_value=None)
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_add_without_python_in_path(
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
        logger_mock.error.assert_called_with(
            "Python interpreter could not be found for the current shell."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._get_environment_path", return_value=None)
    @mock.patch("notebook_environments._get_python", return_value="/usr/bin/python3")
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_add_without_target_environment(
        self,
        logger_mock,
        create_new_kernel_mock,
        get_python_mock,
        get_environment_path_mock,
        sys_mock,
    ):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.add_active_environment()

        # Check that registration is skipped without a target environment.
        self.assertFalse(create_new_kernel_mock.called)

        # Check the error message for a system interpreter.
        logger_mock.error.assert_called_with(
            "Python interpreter is not in a supported environment."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_remove_active_environment(self, get_data_path_mock, logger_mock, sys_mock):
        sys_mock.activate()

        get_data_path_mock.return_value = self.kernels_paths[0]

        # Execute a function from the python package under test to run this case.
        notebook_environments.remove_active_environment()

        self.assertFalse(os.path.exists(self.kernels_paths[0]))

        # Check the message sent after removing the kernel.
        logger_mock.info.assert_called_with(
            "Successfully removed the registered kernel associated with the active environment: %s",
            os.path.basename(self.kernels_paths[0]),
        )

    @mock.patch("notebook_environments._remove_dir")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_not_active_environment(self, logger_mock, remove_dir_mock, sys_mock):
        sys_mock.deactivate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.remove_active_environment()

        # Check for correctness execution of the current function.
        self.assertFalse(remove_dir_mock.called)

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
            "This action is blocked because a specific python environment isn't active."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_dead_kernels(self, get_data_path_mock, logger_mock, sys_mock):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path

        # Remove a fake python interpreter from the current machine.
        self.fs.remove_object(sys_mock.executable)

        # Execute a function from the python package under test to run this case.
        notebook_environments.purge_broken_kernels()

        # Check for correctness execution of the current function.
        self.assertFalse(os.listdir(self.data_path))

        # Check the messages sent after removing broken kernels.
        logger_mock.info.assert_any_call(
            "Successfully removed broken kernels from the user directory."
        )
        logger_mock.info.assert_any_call("Total removed: %d", len(self.kernels_paths))

    @mock.patch("notebook_environments._list_kernels_in")
    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_remove_dead_kernels_error(self, logger_mock, list_kernels_in_mock, sys_mock):
        sys_mock.deactivate()

        # Raise an operating system exception to test a function fault tolerance.
        list_kernels_in_mock.side_effect = OSError(errno.EPERM, "")

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.purge_broken_kernels()

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
            "It's impossible to find and remove broken python kernels."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_check_and_remove_broken_kernel(self, remove_dir_mock, sys_mock):
        sys_mock.deactivate()

        with mock.patch("notebook_environments.io.open") as open_mock:
            # Raise an operating system exception to test a function fault tolerance.
            open_mock.side_effect = OSError(errno.EPERM, "")

            # Execute a function from the python package under test to run this case.
            notebook_environments._check_and_remove_broken_kernel(self.kernels_paths[0])

            # Check the correctness of the passed arguments to a function.
            remove_dir_mock.assert_called_with(self.kernels_paths[0])

    @mock.patch("notebook_environments.shutil.which", return_value="/usr/bin/python3")
    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_check_and_remove_broken_kernel_with_interpreter_name(
        self, remove_dir_mock, which_mock, sys_mock
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        # Set an interpreter name in the kernel specification.
        with io.open(os.path.join(kernel_path, "kernel.json"), mode="wt") as stream_out:
            json.dump({"argv": ["python3"]}, stream_out)

        # Execute a function from the python package under test to run this case.
        notebook_environments._check_and_remove_broken_kernel(kernel_path)

        # Check that the interpreter name is resolved.
        which_mock.assert_called_with("python3")

        # Check that a working kernel is preserved.
        self.assertFalse(remove_dir_mock.called)

    @mock.patch("notebook_environments.shutil.which", return_value=None)
    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_check_and_remove_broken_kernel_with_missing_interpreter(
        self, remove_dir_mock, which_mock, sys_mock
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        # Set a missing interpreter name in the kernel specification.
        with io.open(os.path.join(kernel_path, "kernel.json"), mode="wt") as stream_out:
            json.dump({"argv": ["missing-interpreter"]}, stream_out)

        # Execute a function from the python package under test to run this case.
        notebook_environments._check_and_remove_broken_kernel(kernel_path)

        # Check that the interpreter name is searched.
        which_mock.assert_called_with("missing-interpreter")

        # Check that a kernel with a missing interpreter is removed.
        remove_dir_mock.assert_called_with(kernel_path)

    @mock.patch("notebook_environments._remove_dir")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_check_and_remove_broken_kernel_with_invalid_interpreter(
        self, remove_dir_mock, sys_mock
    ):
        sys_mock.deactivate()

        kernel_path = self.kernels_paths[0]
        # Set an invalid interpreter value in the kernel specification.
        with io.open(os.path.join(kernel_path, "kernel.json"), mode="wt") as stream_out:
            json.dump({"argv": [None]}, stream_out)

        # Execute a function from the python package under test to run this case.
        notebook_environments._check_and_remove_broken_kernel(kernel_path)

        # Check that a kernel with an invalid interpreter is removed.
        remove_dir_mock.assert_called_with(kernel_path)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_show_kernels(self, get_data_path_mock, logger_mock, sys_mock):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path

        self.fs.remove_object(self.kernels_paths[0])
        self.fs.remove_object(self.kernels_paths[1])

        # Execute a function from the python package under test to run this case.
        notebook_environments.show_kernels()

        # Check the kernel information sent to the logger exactly once.
        kernel_path = self.kernels_paths[2]
        logger_mock.info.assert_called_once_with(
            "Kernel %r is stored at: %s", os.path.basename(kernel_path), kernel_path
        )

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
        logger_mock.error.assert_called_with(
            "It's impossible to show python kernels on the working notebook server."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)

    @mock.patch("notebook_environments._logger")
    @mock.patch("notebook_environments._create_new_kernel")
    @mock.patch("notebook_environments._get_data_path")
    @mock.patch.dict("notebook_environments.os.environ", {}, clear=True)
    def test_initialize_new_notebook_environment(
        self,
        get_data_path_mock,
        create_new_kernel_mock,
        logger_mock,
        sys_mock,
    ):
        sys_mock.deactivate()

        get_data_path_mock.return_value = self.data_path

        # Set up kernels for three different languages.
        for kernel_path, language in zip(self.kernels_paths, ("python", "r", "julia")):
            with io.open(os.path.join(kernel_path, "kernel.json"), mode="wt") as stream_out:
                json.dump({"language": language}, stream_out)

        # Execute a function from the python package under test to run this case.
        notebook_environments.initialize_new_notebook_environment()

        # Check that the matching kernel is removed.
        self.assertFalse(os.path.exists(self.kernels_paths[0]))

        # Check that a kernel for another language is preserved.
        self.assertTrue(os.path.isdir(self.kernels_paths[1]))

        # Check that the third kernel is preserved.
        self.assertTrue(os.path.isdir(self.kernels_paths[2]))

        # Check the correctness of the passed arguments to a function.
        create_new_kernel_mock.assert_called_with(
            notebook_environments._get_kernel_name(sys_mock.prefix),
            sys_mock.executable,
            sys_mock.prefix,
        )

        # Check the message sent after initializing the user kernel directory.
        logger_mock.info.assert_called_with("Successfully initialized the user kernel directory.")

    @mock.patch("notebook_environments._logger")
    @mock.patch.dict("notebook_environments.os.environ", {"VIRTUAL_ENV": "test"}, clear=True)
    def test_initialize_new_notebook_environment_error(self, logger_mock, sys_mock):
        sys_mock.activate()

        with self.assertRaises(SystemExit) as system_exit:
            # Execute a function from the python package under test to run this case.
            notebook_environments.initialize_new_notebook_environment()

        # Check the received error message that was sent from the function under test.
        logger_mock.error.assert_called_with(
            "This action is blocked because a specific python environment is active."
        )

        # Check the received exit status code from the function under test.
        self.assertEqual(system_exit.exception.code, errno.EPERM)


if __name__ == "__main__":
    unittest.main()
