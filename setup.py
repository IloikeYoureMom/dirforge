#!/usr/bin/env python3
"""Setup script for DirForge."""

from setuptools import setup, find_packages

setup(
    name="dirforge",
    version="1.1.0",
    description="Web Directory & Resource Brute-Forcer",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="godes",
    url="https://github.com/godes/dirforge",
    packages=find_packages(include=["dirforge", "dirforge.*"]),
    install_requires=[
        "rich>=13.0",
    ],
    entry_points={
        "console_scripts": [
            "dirforge=dirforge.__main__:main",
        ],
    },
    python_requires=">=3.8",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Information Technology",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Security",
        "Topic :: Internet :: WWW/HTTP",
    ],
)
