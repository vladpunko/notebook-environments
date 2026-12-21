#!/usr/bin/env python3

# -*- coding: utf-8 -*-

# Created by: Vladislav Punko <iam.vlad.punko@gmail.com>
# Created date: 2021-05-29

from __future__ import print_function, unicode_literals

import argparse
import base64
import collections
import errno
import hashlib
import io
import json
import logging
import logging.config
import os
import platform
import shutil
import subprocess
import sys

try:
    from collections.abc import Mapping
except ImportError:
    # Use the original location on earlier interpreter versions.
    from collections import Mapping

try:
    _unicode = unicode
except NameError:
    _unicode = str

try:
    from json.decoder import JSONDecodeError
except ImportError:
    # Use this error when decoder exceptions are thrown at this program runtime.
    JSONDecodeError = ValueError


LOGO_32_32 = b"""
iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABmJLR0QA/wD/AP+gvaeTAAAACXBI
WXMAAAN9AAADfQH05qvEAAAAB3RJTUUH3gwMFiI09WvoEQAAA8lJREFUWMPtV11oXEUYPbNuoW20
jdBYqkKMWgsGBKkYIoo/lOJPqlWI+qASUxRRH6QiiFZJBRFbRVDwoaAtkohQlFALpQ+SH9paFYOI
a4VYsEpjg1EUrTGZ+c7xYe9u7t+mV9k3HbjM3e8Oc873zTkzs8B/vbmiAze9MrLKiHsg3mQM7SLP
I9km0pP8ibIZmirO+53jO+491lQCm3aOdVD2McXVIkEaSKL6Xuut9psyGzpy9mQfBgZ4prlLRQgQ
4Q6Cqyk+LmOXoCmJqD1M9iVC93f91vFIkbkLERC1QaTXWdpzcNvNn9L4STz7ZCWiXrq+yNzlIoNM
WgVyiQI/2LB9f4XkbWlAUQkyMK5sGgEsAG2kuDEPMF0RSWheBWhPSGoFDYwIOQDmuETivhwdgOK/
I9CzY2ytlawXxjtJttXUDRKEACNM9UxdIuuoKozG69TWfsA9H009DWof1qx42bmBkEug59XRh0Tb
BatNaLllRv1dDZeg6u/SCkDtVSWHdsCuxsnpFgDPZFxwy+sjF0p8M1HKDLiya51HMGkhgB5gqPby
j+qb/nMyBNw8+kSWU1ZC3O+N1jr+vY7rMAP6NigA8hEJD9CvxFL/QHYfIK9gTNmLKjwR08K3mPIl
fASE7jqwYlXg/JUZDZC8tBEgGwE2tt3gxLNfToPhRtAAGaqVsCoJ2NoMAYmX5Je3vgxe4pikCcFm
CQIgFD1V1bk/nOHwxLYvLoZsqA7MGIFq7LIsAXIubaWY6o+1tszdt//hr9YD6gawPCk0A2AAQwvE
rZCtAUMq8wSJZXlLcFxkW055/7zo3Nm7Bx+s7IGwPntQxLOMgywa+zojQpHHmbPmNO4d7Kv0ZMEV
U3ZG6YvHzFcyBCgdWbCTFnTg+BmEGzJZ00cZxQBUJBYA2XiGwNKfy2+JPJlWvzOehkNrPWuFmJ18
LMszxWobkZ3A3Ox7GQIH3rh1zozPpS1otNSO5lOljcraMBYjAQHQi+6qz33uWXDopd7d1zz97glJ
d1G6QDRnQd83UDLAQMg+BGKCY8Lv0VgCcr+ghAOu8/Def3wn1NRjR8HQlQCoqjpA4SmQADxgUU8C
4Hfu8tHh5lxIzKczr72XofBaDjFAOghguCl3wsxaKsdiCjPg/BaY342Cl5HiBOh/zHo6JTILw65z
/G0IT0asTzXxThiGoLB50R0Oul2Va0cAXQcBgHu/qf+MNLl5CxRegOz8zAGTbFNwbrvrPLSrqQQA
QD/0LsPvv/bD+W6I60BbB+A0gEnIfYsSjmJ5+R3XMfoX/m8F29/KFh8JVGI+owAAAABJRU5ErkJg
gg==
"""

LOGO_64_64 = b"""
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
bn8AAAAASUVORK5CYII=
"""

# Store each kernel's name and directory.
_kernel_info = collections.namedtuple(
    typename="kernel_info", field_names=("name", "path")
)

logging.basicConfig(format="%(levelname)s :: %(name)s :: %(message)s")
# Create a new instance of the preferred reporting system for this program.
_logger = logging.getLogger("notebook_environments")


__all__ = (
    "add_active_environment",
    "initialize_new_notebook_environment",
    "purge_broken_kernels",
    "remove_active_environment",
    "show_kernels",
)

__version__ = "0.8.16"


def _get_python():
    # Find the interpreter available to the current shell.
    interpreter = shutil.which("python") or shutil.which("python3")
    if interpreter is None:
        return None

    return os.path.abspath(interpreter)


def _in_virtual_environment(prefix):
    # Resolve aliases before comparing environment paths.
    prefix = os.path.realpath(prefix)

    # A configuration file identifies a standard virtual environment.
    # See information: https://www.python.org/dev/peps/pep-0405
    if os.path.isfile(os.path.join(prefix, "pyvenv.cfg")):
        return True

    # A metadata directory identifies another supported environment.
    if os.path.isdir(os.path.join(prefix, "conda-meta")):
        return True

    # Match shell indicators to the selected environment.
    for path in (os.getenv("CONDA_PREFIX"), os.getenv("VIRTUAL_ENV")):
        if path and os.path.realpath(path) == prefix:
            return True

    # Check the running interpreter only when its prefix matches this path.
    if prefix != os.path.realpath(sys.prefix):
        return False

    if hasattr(sys, "real_prefix"):
        return True

    return getattr(sys, "base_prefix", sys.prefix) != sys.prefix


def _get_environment_path(interpreter):
    prefix = os.path.dirname(os.path.dirname(interpreter))

    # Check whether the interpreter belongs to a supported environment.
    if _in_virtual_environment(prefix):
        return prefix

    return None


def _get_active_environment():
    # Resolve the shell environment used to register and remove kernels.
    interpreter = _get_python()
    if interpreter is None:
        _logger.debug(
            "Executable lookup returned no interpreter for the current shell."
        )
        _logger.error(
            "Python interpreter could not be found for the current shell environment."
        )
        # Stop this program runtime and return the exit status code.
        sys.exit(errno.EPERM)

    prefix = _get_environment_path(interpreter)
    if prefix is None:
        _logger.debug(
            "No supported environment marker was found for interpreter: %s", interpreter
        )
        _logger.error(
            "Python interpreter does not belong to any supported environment."
        )
        # Stop this program runtime and return the exit status code.
        sys.exit(errno.EPERM)

    return interpreter, prefix


def _get_data_path(*subdirs):
    # Use the custom data directory when set.
    user_data_dir = os.getenv("JUPYTER_DATA_DIR")
    if user_data_dir:
        return os.path.join(os.path.expanduser(user_data_dir), *subdirs)

    paths_spec = {
        # Set the main path to store notebook server settings on mac operating systems.
        "darwin": os.path.join(os.path.expanduser("~/Library/Jupyter"), *subdirs),
        # Set the main path to store notebook server settings on unix operating systems.
        "linux": os.path.join(os.path.expanduser("~/.local/share/jupyter"), *subdirs),
    }

    system = platform.system().lower()
    try:
        return paths_spec[system]
    except KeyError:
        _logger.debug("Unsupported operating system identifier: %s", system)
        _logger.error("This user's operating system isn't supported now.")
        # Stop this program runtime and return the exit status code.
        sys.exit(errno.EPERM)


def _get_kernel_name(prefix=None):
    # Use the current environment when no environment path is provided.
    if prefix is None:
        prefix = sys.prefix

    # Create a stable kernel name from the environment path.
    return hashlib.sha256(os.path.realpath(prefix).encode()).hexdigest()


def _list_kernels_in(kernels_path):
    try:
        entries = os.listdir(kernels_path)
    except OSError as err:
        if err.errno in (errno.ENOENT, errno.ENOTDIR):
            _logger.warning("There are no python kernels in a determined path.")

            return None
        else:
            raise

    for kernel_name in entries:
        kernel_path = os.path.join(kernels_path, kernel_name)

        if os.path.isdir(kernel_path) and os.path.isfile(
            os.path.join(kernel_path, "kernel.json")
        ):
            # Record this kernel's directory and name.
            yield _kernel_info(name=kernel_name, path=kernel_path)


def _read_kernel_specification(kernel_path):
    try:
        with io.open(
            os.path.join(kernel_path, "kernel.json"), mode="rt", encoding="utf-8"
        ) as stream_in:
            # Read the kernel metadata from its specification.
            kernel_spec = json.load(stream_in)
    except (IOError, OSError, UnicodeError, JSONDecodeError):
        return None

    # A kernel specification must contain an object with named fields.
    return kernel_spec if isinstance(kernel_spec, Mapping) else None


def _write_kernel_specification(kernel_path, interpreter, prefix):
    kernel_spec = {
        "argv": [
            interpreter,
            "-m",
            "ipykernel_launcher",
            "-f",
            "{connection_file!s}",
        ],
        "display_name": "{0!s} --> {1!s}".format(prefix, os.path.basename(prefix)),
        # Run code cells with the selected interpreter.
        "language": "python",
    }

    try:
        with io.open(
            os.path.join(kernel_path, "kernel.json"), mode="wt", encoding="utf-8"
        ) as stream_out:
            # Create a new kernel specification on the current machine.
            stream_out.write(
                _unicode(json.dumps(kernel_spec, ensure_ascii=False, indent=2))
            )
    except (IOError, OSError) as err:
        _logger.debug(
            "Could not write the kernel specification at: %s",
            kernel_path,
            exc_info=True,
        )
        _logger.error(
            "It's impossible to create a new specification on the current machine."
        )
        # Stop this program runtime and return the exit status code.
        sys.exit(getattr(err, "errno", errno.EIO))


def _provide_required_packages(interpreter, prefix):
    env = os.environ.copy()
    # Keep kernel packages out of the user's shared site-packages.
    env["PIP_USER"] = "0"

    # Allow installation when isolation is not detected automatically.
    if os.path.isdir(os.path.join(prefix, "conda-meta")):
        env["PIP_REQUIRE_VIRTUALENV"] = "0"

    with io.open(os.devnull, mode="wb") as devnull:
        # Check whether the required module is already available.
        return_code = subprocess.call(
            [
                interpreter,
                "-c",
                "__import__('ipykernel')",
            ],
            stdout=devnull,
            stderr=devnull,
        )
        if return_code == 0:
            return None

        # Select an installer for the target interpreter.
        command = [interpreter, "-m", "pip", "install", "ipykernel"]
        return_code = subprocess.call(
            [
                interpreter,
                "-m",
                "pip",
                "--version",
            ],
            stdout=devnull,
            stderr=devnull,
        )
        if return_code != 0:
            # Use a fallback installer when the default is unavailable.
            installer_executable = shutil.which("uv")
            if installer_executable is None:
                _logger.debug(
                    "Installer check for %r failed with code: %d",
                    interpreter,
                    return_code,
                )
                _logger.error(
                    "No package installer was found for the target environment.\n"
                    "Install the required packages using your preferred "
                    "package manager.\n"
                    "python -m pip install ipykernel"
                )
                # Stop this program runtime and return the exit status code.
                sys.exit(errno.EPERM)
            # Install into the environment selected by the interpreter path.
            command = [
                installer_executable,
                "pip",
                "install",
                "--python",
                interpreter,
                "ipykernel",
            ]

        # Install the missing module for the selected interpreter.
        try:
            subprocess.check_call(
                command,
                stdout=devnull,
                stderr=sys.stderr,  # use this system stream to show all package errors
                env=env,
            )
        except subprocess.CalledProcessError as err:
            _logger.debug(
                "Installation command %r failed with exit status: %d",
                command,
                err.returncode,
                exc_info=True,
            )
            _logger.error(
                "Unable to install required packages in the target environment.\n"
                "Update the package installation tools for that "
                "environment and try again."
            )
            # Stop this program runtime and return the exit status code.
            sys.exit(getattr(err, "errno", errno.EPERM))


def _write_python_logos(kernel_path):
    logos_spec = {
        "logo-32x32.png": LOGO_32_32,
        "logo-64x64.png": LOGO_64_64,
    }

    for logo_name, logo_image in logos_spec.items():
        logo_path = os.path.join(kernel_path, logo_name)
        try:
            with io.open(logo_path, mode="wb") as stream_out:
                # Create a new python logo on the current machine.
                stream_out.write(base64.b64decode(logo_image))
        except (IOError, OSError) as err:
            _logger.debug(
                "Could not write python logo to: %s", logo_path, exc_info=True
            )
            _logger.error(
                "It's impossible to create python logos on the current machine."
            )
            # Stop this program runtime and return the exit status code.
            sys.exit(getattr(err, "errno", errno.EIO))


def _get_kernel_interpreter(kernel_spec):
    if kernel_spec is None:
        # An unreadable or invalid specification has no usable command.
        return None

    # The first command argument identifies the kernel interpreter.
    command = kernel_spec.get("argv")
    # Accept only a nonempty argument list whose first item is text.
    if isinstance(command, list) and command and isinstance(command[0], _unicode):
        return command[0]

    # A missing or invalid command cannot identify an interpreter.
    return None


def _get_kernel_environment_name(interpreter):
    if not interpreter:
        return "unknown"

    # Find the environment root from the interpreter path.
    prefix = os.path.dirname(os.path.dirname(interpreter))

    return os.path.basename(prefix) or "unknown"


def _is_interpreter_available(interpreter):
    # A missing interpreter command cannot start a kernel.
    if interpreter is None:
        return False

    # Resolve interpreter names before checking whether they are accessible.
    if os.path.sep not in interpreter:
        interpreter = shutil.which(interpreter)
        if interpreter is None:
            return False

    # Confirm that the resolved interpreter is an executable file.
    return os.path.isfile(interpreter) and os.access(interpreter, os.X_OK)


def _remove_broken_python_kernel(kernel_path):
    kernel_spec = _read_kernel_specification(kernel_path)

    # Keep kernels whose language is not python or cannot be determined.
    if not _has_python_language(kernel_spec):
        return False

    # Remove a kernel when its interpreter is missing or cannot be executed.
    if not _is_interpreter_available(_get_kernel_interpreter(kernel_spec)):
        _remove_dir(kernel_path)

        # Report that the broken kernel was removed.
        return True

    # Keep kernels whose interpreters are available.
    return False


def _has_python_language(kernel_spec):
    # Ignore invalid specifications and kernels for other languages.
    return kernel_spec is not None and kernel_spec.get("language") == "python"


def _create_dir(kernel_path):
    try:
        # Create a new directory on the current machine.
        os.makedirs(kernel_path)
    except OSError as err:
        if err.errno == errno.EEXIST and os.path.isdir(kernel_path):
            pass
        else:
            _logger.debug(
                "Could not create kernel directory: %s", kernel_path, exc_info=True
            )
            _logger.error(
                "It's impossible to create a new directory on the current machine."
            )
            # Stop this program runtime and return the exit status code.
            sys.exit(getattr(err, "errno", errno.EPERM))


def _remove_dir(kernel_path):
    try:
        if os.path.islink(kernel_path):
            os.unlink(kernel_path)
        else:
            # Remove the kernel directory tree.
            shutil.rmtree(kernel_path)
    except OSError as err:
        _logger.debug(
            "Could not remove kernel directory: %s", kernel_path, exc_info=True
        )
        _logger.error("It's impossible to remove a directory from the current machine.")
        # Stop this program runtime and return the exit status code.
        sys.exit(getattr(err, "errno", errno.EPERM))


def _create_new_kernel(kernel_name, interpreter, prefix):
    kernel_path = _get_data_path("kernels", kernel_name)

    _provide_required_packages(interpreter, prefix)
    _create_dir(kernel_path)
    _write_kernel_specification(kernel_path, interpreter, prefix)
    _write_python_logos(kernel_path)


def add_active_environment():
    # Find the interpreter to register as a kernel.
    interpreter, prefix = _get_active_environment()

    # Register the active environment as a kernel.
    _create_new_kernel(_get_kernel_name(prefix), interpreter, prefix)
    _logger.info(
        "Successfully added a new kernel for environment: %s", os.path.basename(prefix)
    )
    _logger.info("Environment path: %s", prefix)


def remove_active_environment():
    # Find the same environment used when the kernel was registered.
    _, prefix = _get_active_environment()

    # Remove the kernel registered for this environment when it exists.
    kernel_path = _get_data_path("kernels", _get_kernel_name(prefix))
    if os.path.lexists(kernel_path):
        _remove_dir(kernel_path)
        _logger.info(
            "Successfully removed the kernel for the active environment: %s",
            os.path.basename(prefix),
        )


def purge_broken_kernels():
    removed_count = 0
    try:
        # Find and remove broken python kernels from the working notebook server.
        kernels_path = _get_data_path("kernels")
        for kernel_info in _list_kernels_in(kernels_path):
            if _remove_broken_python_kernel(kernel_info.path):
                removed_count += 1
    except OSError as err:
        _logger.debug("Could not inspect kernel directories.", exc_info=True)
        _logger.error("It's impossible to find and remove broken python kernels.")
        # Stop this program runtime and return the exit status code.
        sys.exit(getattr(err, "errno", errno.EPERM))
    _logger.info("Successfully removed broken kernels from the user directory.")
    _logger.info("Total removed: %d", removed_count)


def initialize_new_notebook_environment():
    # Select the interpreter from the current shell before changing any kernels.
    interpreter = _get_python()
    if interpreter is None:
        _logger.debug(
            "Executable lookup returned no interpreter for the current shell."
        )
        _logger.error(
            "Python interpreter could not be found for the current shell environment."
        )
        # Stop this program runtime and return the exit status code.
        sys.exit(errno.EPERM)

    prefix = os.path.dirname(os.path.dirname(interpreter))

    # Initialization is allowed only for a system interpreter.
    if _in_virtual_environment(prefix):
        _logger.debug("Active virtual environment: %s", prefix)
        _logger.error(
            "This action is blocked because a specific python environment is active."
        )
        # Stop this program runtime and return the exit status code.
        sys.exit(errno.EPERM)

    # Python kernels in the user directory are removed before adding the current one.
    for kernel_info in _list_kernels_in(_get_data_path("kernels")):
        kernel_spec = _read_kernel_specification(kernel_info.path)
        if _has_python_language(kernel_spec):
            _remove_dir(kernel_info.path)

    # Add the shell interpreter as the main python kernel.
    _create_new_kernel(_get_kernel_name(prefix), interpreter, prefix)
    _logger.info("Successfully initialized the user kernel directory.")


def show_kernels():
    try:
        # Show each environment with its recorded interpreter.
        kernels_path = _get_data_path("kernels")
        for kernel_info in _list_kernels_in(kernels_path) or ():
            # Ignore kernels for other languages and invalid specifications.
            kernel_spec = _read_kernel_specification(kernel_info.path)
            if not _has_python_language(kernel_spec):
                continue

            interpreter = _get_kernel_interpreter(kernel_spec)
            environment_name = _get_kernel_environment_name(interpreter)

            # Report broken kernels as errors with their environment names.
            if not _is_interpreter_available(interpreter):
                _logger.error(
                    "broken kernel %r with python: %s",
                    environment_name,
                    interpreter or "unknown",
                )
                continue

            # Print working kernels regardless of the logging level.
            message = "kernel {0!r} with python: {1!s}".format(
                environment_name, interpreter
            )
            # Keep this output ahead of errors written to stderr.
            print(message, flush=True)
    except OSError as err:
        _logger.debug("Could not inspect kernel directories.", exc_info=True)
        _logger.error(
            "It's impossible to show python kernels on the working notebook server."
        )
        # Stop this program runtime and return the exit status code.
        sys.exit(getattr(err, "errno", errno.EPERM))


def main():  # pragma: no cover
    # Create a new instance of the preferred argument parser.
    parser = argparse.ArgumentParser(
        description="Manage python virtual environments on the working notebook server."
    )
    parser.add_argument("-v", "--version", action="version", version=str(__version__))
    parser.add_argument(
        "-d",
        "--debug",
        action="store_const",
        const=logging.DEBUG,  # level must be an int or a str
        default=logging.INFO,
        dest="logging_level",
        help="print a lot of debugging statements while executing user's commands",
    )

    # Prevent the users from using two or more arguments at this program runtime.
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-a",
        "--add",
        action="store_const",
        const=add_active_environment,
        dest="user_command",
        help="add an active python environment to the working notebook server",
    )
    group.add_argument(
        "-r",
        "--remove",
        action="store_const",
        const=remove_active_environment,
        dest="user_command",
        help=(
            "find and remove an active python environment from "
            "the working notebook server"
        ),
    )
    group.add_argument(
        "-p",
        "--purge",
        action="store_const",
        const=purge_broken_kernels,
        dest="user_command",
        help="find and remove broken python kernels from the working notebook server",
    )
    group.add_argument(
        "-i",
        "--initialize",
        action="store_const",
        const=initialize_new_notebook_environment,
        dest="user_command",
        help="find and remove all python kernels and add the working interpreter",
    )
    group.add_argument(
        "-s",
        "--show",
        action="store_const",
        const=show_kernels,
        dest="user_command",
        help="show active python kernels on the working notebook server",
    )

    try:
        arguments = parser.parse_args()

        # Set a new logging level of the preferred reporting system.
        _logger.setLevel(arguments.logging_level)

        # Execute a command on the current machine.
        arguments.user_command()
    except KeyboardInterrupt as err:
        _logger.debug("The command was interrupted by the user.", exc_info=True)
        _logger.error("Stop this program runtime on the current machine.")
        # Stop this program runtime and return the exit status code.
        sys.exit(getattr(err, "errno", errno.EINTR))


if __name__ == "__main__":
    main()
