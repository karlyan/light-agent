# Contributing to Light Agent

Thank you for your interest in contributing to Light Agent! We welcome contributions from the community.

## How to Contribute

### Reporting Bugs

If you find a bug, please open an issue on GitHub with:
- A clear description of the problem
- Steps to reproduce the issue
- Expected vs actual behavior
- Your environment (Python version, OS, etc.)

### Suggesting Features

Feature suggestions are welcome! Please open an issue with:
- A clear description of the feature
- Use cases and examples
- Any implementation ideas you have

### Pull Requests

We love pull requests! Here's how to submit one:

1. **Fork the repository** and create your branch from `main`:
   ```bash
   git checkout -b feature/my-new-feature
   ```

2. **Make your changes**:
   - Write clear, documented code
   - Follow the existing code style
   - Add tests for new functionality
   - Update documentation as needed

3. **Run tests and linting**:
   ```bash
   # Run tests
   uv run pytest
   
   # Format code
   uv run ruff format .
   
   # Check linting
   uv run ruff check .
   ```

4. **Commit your changes**:
   - Use clear, descriptive commit messages
   - Reference any related issues

5. **Push to your fork** and submit a pull request

## Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/karlyan/light-agent.git
   cd light-agent
   ```

2. Create a virtual environment and install dependencies:
   ```bash
   uv venv
   uv pip install -e ".[dev]"
   ```

3. Set up your environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your API keys
   ```

4. Run tests to verify setup:
   ```bash
   uv run pytest
   ```

## Code Style

- We use [Ruff](https://github.com/astral-sh/ruff) for formatting and linting
- All Python files must include the license header:
  ```python
  # Copyright (c) 2025 Karl Yan
  # SPDX-License-Identifier: MIT
  ```
- Follow PEP 8 guidelines
- Use type hints where appropriate
- Write docstrings for public functions and classes

## Testing

- Write tests for new features
- Ensure all tests pass before submitting PR
- Aim for good test coverage

## Documentation

- Update README.md if you change functionality
- Update docs/AGENT_CONFIG_GUIDE.md for configuration changes
- Add docstrings to new functions and classes
- Include examples for new features

## Code Review Process

1. Maintainers will review your PR
2. Address any feedback or requested changes
3. Once approved, your PR will be merged

## Questions?

Feel free to open an issue or discussion if you have questions!

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
