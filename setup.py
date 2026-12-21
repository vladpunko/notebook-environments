#!/usr/bin/env python

# -*- coding: utf-8 -*-

# Created by: Vladislav Punko <iam.vlad.punko@gmail.com>
# Created date: 2021-05-29

from __future__ import print_function, unicode_literals

import io
import platform

try:
    from setuptools import setup
except ImportError:
    # Use the standard module to build and distribute this python package.
    from distutils.core import setup

from notebook_environments import __version__

_os_name = platform.system().lower()
# Make sure this python package is compatible with the current operating system.
if _os_name == "windows" or _os_name.startswith("cygwin"):
    raise RuntimeError("Windows is not supported.")


with io.open("README.md", mode="rt", encoding="utf-8") as stream_in:
    # Load the readme file and use it as the long description for this python package.
    _long_description = stream_in.read()


setup(
    name="notebook-environments",
    version=__version__,
    description="Manage python virtual environments on the working notebook server",
    long_description=_long_description,
    long_description_content_type="text/markdown",
    author="Vladislav Punko",
    author_email="iam.vlad.punko@gmail.com",
    license="MIT",
    url="https://github.com/vladpunko/notebook-environments",
    project_urls={
        "Issue tracker": "https://github.com/vladpunko/notebook-environments/issues",
        "Source code": "https://github.com/vladpunko/notebook-environments",
    },
    entry_points={
        "console_scripts": [
            "notebook-environments=notebook_environments:main",
        ],
    },
    python_requires=">=3.8",
    platforms=["macOS", "POSIX"],
    py_modules=["notebook_environments"],
    # Install the shell wrapper alongside the console entry point.
    scripts=["n.sh"],
    extras_require={
        "dev": [
            "black>=24.8",
            "isort>=5.13",
            "tox>=4",
        ],
    },
    classifiers=[
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "Intended Audience :: System Administrators",
        "Operating System :: MacOS :: MacOS X",
        "Operating System :: POSIX",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Programming Language :: Python :: 3.14",
        "Programming Language :: Python :: 3.15",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Utilities",
    ],
)
