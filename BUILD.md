# Build Guide - Light Agent

This document explains how to build and distribute the `light-agent` Python package.

## Prerequisites

- Python >= 3.10
- `uv` package manager (recommended) or `pip`

## Build Methods

### Method 1: Using uv (Recommended) ✨

`uv` provides fast and reliable builds with automatic dependency management.

```bash
# Clean previous builds (optional)
rm -rf dist/ build/ src/*.egg-info

# Build both source distribution (sdist) and wheel
uv build

# Build only wheel
uv build --wheel

# Build only source distribution
uv build --sdist

# Specify output directory
uv build -o dist/
```

**Output:**
- `dist/light_agent-0.1.0-py3-none-any.whl` - Wheel distribution (~48KB)
- `dist/light_agent-0.1.0.tar.gz` - Source distribution (~59KB)

### Method 2: Using pip + build

```bash
# Install build tool
pip install build

# Build package
python -m build

# Clean build
rm -rf dist/ build/ src/*.egg-info
python -m build
```

### Method 3: Using setuptools directly

```bash
# Install setuptools and wheel
pip install setuptools wheel

# Build
python setup.py sdist bdist_wheel
```

## Installation from Built Package

### Install from wheel (faster)

```bash
# Install locally built wheel
pip install dist/light_agent-0.1.0-py3-none-any.whl

# Or using uv
uv pip install dist/light_agent-0.1.0-py3-none-any.whl
```

### Install from source distribution

```bash
pip install dist/light_agent-0.1.0.tar.gz
```

### Install in development mode

```bash
# Editable install - changes to source code take effect immediately
uv pip install -e .

# Or with pip
pip install -e .
```

## Publishing to PyPI

### Test PyPI (Recommended for testing)

```bash
# Install twine
uv pip install twine

# Upload to Test PyPI
twine upload --repository testpypi dist/*

# Install from Test PyPI to verify
pip install --index-url https://test.pypi.org/simple/ light-agent
```

### Production PyPI

```bash
# Upload to PyPI (requires credentials)
twine upload dist/*

# Or use uv publish (if available)
uv publish
```

### Using GitHub Actions (CI/CD)

Create `.github/workflows/publish.yml`:

```yaml
name: Publish to PyPI

on:
  release:
    types: [published]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Install uv
        uses: astral-sh/setup-uv@v3
      
      - name: Build package
        run: uv build
      
      - name: Publish to PyPI
        env:
          TWINE_USERNAME: __token__
          TWINE_PASSWORD: ${{ secrets.PYPI_API_TOKEN }}
        run: |
          uv pip install twine
          twine upload dist/*
```

## Verifying the Build

### Check package metadata

```bash
# Using uv
uv pip show light-agent

# Using pip
pip show light-agent
```

### Test the command-line tool

```bash
# After installation
light-agent --help
light-agent --version
light-agent --validate
```

### Run tests

```bash
# Install with dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest
```

## Build Configuration

The build is configured in `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "light-agent"
version = "0.1.0"
# ... other settings

[project.scripts]
light-agent = "main:run"  # Entry point for CLI
```

## Common Build Issues

### 1. Missing dependencies

```bash
# Solution: Install build dependencies
uv pip install setuptools wheel build
```

### 2. Old build artifacts

```bash
# Solution: Clean and rebuild
rm -rf dist/ build/ src/*.egg-info
uv build
```

### 3. Module not found after install

```bash
# Solution: Reinstall in development mode
uv pip install -e .
```

### 4. Entry point not working

Ensure `pyproject.toml` has correct entry point:
```toml
[project.scripts]
light-agent = "main:run"
```

## Version Management

### Update version

Edit `pyproject.toml`:
```toml
[project]
version = "0.2.0"  # Bump version
```

### Best practices

- **Semantic Versioning**: MAJOR.MINOR.PATCH (e.g., 1.2.3)
  - MAJOR: Breaking changes
  - MINOR: New features (backward compatible)
  - PATCH: Bug fixes

- **Pre-release versions**: 
  - `0.1.0a1` - Alpha
  - `0.1.0b1` - Beta
  - `0.1.0rc1` - Release candidate

## Distribution Checklist

Before publishing:

- [ ] Update version in `pyproject.toml`
- [ ] Update `CHANGELOG.md` with changes
- [ ] Run all tests: `pytest`
- [ ] Run linter: `uv tool run ruff check .`
- [ ] Format code: `uv tool run ruff format .`
- [ ] Clean build: `rm -rf dist/ build/ && uv build`
- [ ] Test installation locally: `uv pip install dist/*.whl`
- [ ] Test CLI: `light-agent --help`
- [ ] Validate config: `light-agent --validate`
- [ ] Tag release in git: `git tag v0.1.0`
- [ ] Push tags: `git push --tags`
- [ ] Upload to Test PyPI first
- [ ] Upload to Production PyPI

## Clean Up

```bash
# Remove all build artifacts
rm -rf dist/ build/ src/*.egg-info

# Remove installed package
uv pip uninstall light-agent

# Or with pip
pip uninstall light-agent
```

## Quick Reference

```bash
# Development workflow
uv pip install -e ".[dev]"      # Install in dev mode
pytest                           # Run tests
uv tool run ruff format .       # Format code
uv tool run ruff check .        # Check code

# Build workflow
rm -rf dist/ build/             # Clean
uv build                        # Build package
uv pip install dist/*.whl       # Test locally
light-agent --version           # Verify

# Publish workflow
twine check dist/*              # Validate package
twine upload --repository testpypi dist/*  # Test upload
twine upload dist/*             # Production upload
```

## Additional Resources

- [Python Packaging Guide](https://packaging.python.org/)
- [uv Documentation](https://docs.astral.sh/uv/)
- [PyPI Publishing Guide](https://packaging.python.org/guides/distributing-packages-using-setuptools/)
- [Semantic Versioning](https://semver.org/)
