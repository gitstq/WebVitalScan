"""
WebVitalScan - Lightweight Frontend Code Health Intelligence Diagnostic Engine
轻量级前端代码健康度智能诊断引擎
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="webvitalscan",
    version="1.0.0",
    description="Lightweight Frontend Code Health Intelligence Diagnostic Engine",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="SoloBot",
    license="MIT",
    python_requires=">=3.8",
    packages=find_packages(),
    py_modules=["webvitalscan"],
    entry_points={
        "console_scripts": [
            "webvitalscan=webvitalscan:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Quality Assurance",
        "Topic :: Software Development :: Testing",
    ],
    keywords=["frontend", "health", "diagnostic", "react", "vue", "svelte", "angular", "code-quality", "cli"],
)
