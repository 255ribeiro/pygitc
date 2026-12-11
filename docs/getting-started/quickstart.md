# Quickstart

A ten-minute tour. Every command below accepts `--dry-run` to preview and `-h` for help.

## A repository and a first commit

```console
$ pygitc init demo -b main
$ cd demo
$ echo "# demo" > README.md
$ pygitc stage add README.md
$ pygitc commit create -m "First commit"
$ pygitc status
On branch main
Nothing to commit, working tree clean.
```

## Branches

```console
$ pygitc branch create feature/login --switch
$ pygitc branch list
  main          1a2b3c4
* feature/login 1a2b3c4
$ pygitc branch switch main
```

## Merging

```console
$ pygitc merge start feature/login
merge complete. HEAD is 9f8e7d6
```

If there are conflicts, pygitc lists them. Fix the files, then run
`pygitc stage add <files>` and `pygitc merge continue`, or `pygitc merge abort`.

## Submodules

Add a library from a URL into a folder that does not exist yet:

```console
$ pygitc subm add vendor/http -u https://github.com/acme/http.git
… Folder 'vendor/http' does not exist. Create it and add the submodule? [y/N] y
```

Turn a folder of your project into its own repository, keeping its history:

```console
$ pygitc subm add libs/core --dry-run     # look first
$ pygitc subm add libs/core -u git@github.com:acme/core.git
```

Check them:

```console
$ pygitc subm list
```

Read the [submodule guide](../guide/submodules.md) for everything else.

## For scripts

```console
$ pygitc --json status | jq .branch
"main"
$ pygitc --yes subm add libs/x -u "$URL" || echo "failed with $?"
```
