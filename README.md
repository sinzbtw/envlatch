**English** · [Русский](https://github.com/sinzbtw/envlatch/blob/main/README.ru.md)

# EnvLatch

Validate `.env` files against one contract and compare environments without exposing values. Run EnvLatch before starting a service or in CI to catch missing settings, invalid values, and configuration drift.

[![CI](https://github.com/sinzbtw/envlatch/actions/workflows/ci.yml/badge.svg)](https://github.com/sinzbtw/envlatch/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/envlatch)](https://pypi.org/project/envlatch/)

Python 3.10+ · No runtime dependencies · [MIT license](https://github.com/sinzbtw/envlatch/blob/main/LICENSE)

## Quick start

In a fresh Python virtual environment, install EnvLatch from PyPI:

~~~sh
python -m pip install envlatch
~~~

In an empty folder, create `.env.example` with the keys your application expects:

~~~dotenv
APP_ENV=
PORT=
~~~

Create `.env` with one of the two keys:

~~~dotenv
APP_ENV=development
~~~

~~~sh
envlatch --template .env.example --env .env
~~~

~~~text
ERROR [missing_key] .env: Required key 'PORT' is missing.
FAIL: 2 required key(s), 1 error(s), 0 warning(s). Values are never displayed.
~~~

The command exits with code `1`. Add `PORT=8000` to `.env` and run it again. It exits with code `0`:

~~~text
PASS: 2 required key(s), 0 error(s), 0 warning(s). Values are never displayed.
~~~

Commit `.env.example` and keep real `.env` files local. Template values do not supply defaults. Use `python -m envlatch` if the console command is unavailable.

## Compare environments

Run these commands from a [source checkout](https://github.com/sinzbtw/envlatch) with EnvLatch installed. The committed files use synthetic data.

~~~sh
envlatch compare --config examples/compare/envlatch.json
~~~

This checks dev, staging, and production against one contract. Swap production for the sample with drift:

~~~sh
envlatch compare --config examples/compare/envlatch.json --env dev=examples/compare/dev.env --env production=examples/compare/drift.env
~~~

The second command exits `1` and flags a missing `API_TOKEN`, an invalid `PORT`, and a difference in `LOG_LEVEL`. It prints neither value. Equality checks run only for explicitly selected keys. See the [comparison reference](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#compare-dev-staging-and-production).

## Configure the contract

- Require every template key by default. Use `--optional` for settings that may be missing or blank, and `--strict` to reject extra keys. Use `--allow-extra` for named exceptions.
- Pass multiple `--env` paths to validate a layered environment. Later files override earlier entries. Use `compare` for separate environments.
- Use an explicit JSON config to store file paths, optional keys, types, and constraints such as allowed values, integer bounds, and string lengths.
- Use `requires` to make an optional setting mandatory when another variable has a nonblank value. Try it with `envlatch --config examples/requires/envlatch.json`.
- Choose text, JSON, or GitHub Actions annotations. Exit codes are `0` for no errors, `1` for validation errors, and `2` for input or usage errors.

EnvLatch accepts a [single-line dotenv dialect](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#supported-dotenv-syntax). It reads local files without expanding references, executing shell commands, contacting services, or loading settings into the current process. Reports may include names, paths, and line numbers.

## GitHub Actions

This example job uses a synthetic `.env` in the runner's temporary directory. Save it as a workflow in a repository that contains the two-key `.env.example` from the quick start:

~~~yaml
name: Validate dotenv files
on: [push, pull_request]
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: '3.13'
      - run: python -m pip install envlatch==0.10.0
      - name: Validate a synthetic environment
        run: |
          printf '%s\n' 'APP_ENV=development' 'PORT=8000' > "$RUNNER_TEMP/demo.env"
          envlatch --template .env.example --env "$RUNNER_TEMP/demo.env" --strict --format github
~~~

The job passes as written. Remove the `PORT` assignment from `printf` to see a `missing_key` annotation and a failed check. In your own workflow, point `--env` at the file your application uses or generates.

## Reference and development

- [Configuration and overrides](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#project-configuration) · [Types](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#optional-type-checks) · [Value constraints](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#value-constraints)
- [Conditional requirements](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#conditional-requirements)
- [JSON reports](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#json-reports) · [GitHub annotations](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#github-actions-annotations) · [Python API](https://github.com/sinzbtw/envlatch/blob/main/docs/reference.md#python-api)
- For a source install, run `python -m pip install .` from a checkout in your virtual environment. See [contributing](https://github.com/sinzbtw/envlatch/blob/main/CONTRIBUTING.md) for development and tests, and [publishing](https://github.com/sinzbtw/envlatch/blob/main/PUBLISHING.md) for release checks.
- Use the [issue forms](https://github.com/sinzbtw/envlatch/issues/new/choose) for bugs and feature requests. See the [security policy](https://github.com/sinzbtw/envlatch/blob/main/SECURITY.md) for private reports and the [code of conduct](https://github.com/sinzbtw/envlatch/blob/main/CODE_OF_CONDUCT.md) for participation.
