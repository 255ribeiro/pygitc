# Installation

## Requirements

* **Python 3.10+**
* **git 2.38+** on your `PATH`. pygitc checks this at startup. Run `pygitc --version` to
  see which git it found.
* `git subtree` to convert folders while **keeping their history**. It ships with Git for
  Windows and most Linux and macOS packages. Without it, use `pygitc subm add --fresh`.

## As a tool

```console
pipx install pygitc
```

## From source, with Poetry

```console
git clone https://github.com/OWNER/pygitc.git
cd pygitc
poetry install              # the app plus the development tools
poetry run pygitc --help
```

To build the documentation as well (needs Python 3.11+):

```console
poetry install --with docs
poetry run zensical serve   # http://localhost:8000
```

## Shell completion

pygitc is built with Click, so completion comes for free:

=== "bash"

    ```bash
    echo 'eval "$(_PYGITC_COMPLETE=bash_source pygitc)"' >> ~/.bashrc
    ```

=== "zsh"

    ```zsh
    echo 'eval "$(_PYGITC_COMPLETE=zsh_source pygitc)"' >> ~/.zshrc
    ```

=== "fish"

    ```fish
    _PYGITC_COMPLETE=fish_source pygitc > ~/.config/fish/completions/pygitc.fish
    ```

## Check the installation

```console
$ pygitc --version
pygitc 0.1.0 (GitPython 3.1.45, git 2.50.1)
```
