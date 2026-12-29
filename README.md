# veluxtinyapi

Tiny api to control Velux shutter using the Velux Active KIX 300

## Installation

```
pip install https://github.com/thica/veluxtinyapi/archive/refs/tags/Repository_v1.0.0.zip
```

## A short example

```python
from veluxtinyapi import cVelux

oVelux = cVelux()
oVelux.bVerbose = False             # Can be True or False, default is False
oVelux.bRaiseExceptions = True      # Flag if you want exceptions, or just True/False as return values. Default is False

if oVelux.Logon(uUserName="name@mail.com",uPassword="mypassword"):
            oVelux.SetState(uModuleName="shuttername",uState="20")                                                   # short form
            oVelux.SetState(uHomeName="myhomename",uRoomName="myroomname", uModuleName="shuttername", uState="down") # detailed form
```

uState could be one of the following:

* "close"
* "closed"
* "down"
* "open"
* "opened"
* "up"

or an integer value between 0 and 100

The module has a very simple command line interface which expects four parameter

```
veluxtinyapi USERNAME PASSWORD MODULENAME STATE
```

The command is available after the installation with pip. The exit code is 0, if the state has been set, otherwise 1.

## Create a release

1. Change the version in `pyproject.toml`, commit and push
2. Run `python make_release_zip.py`
3. Create a GitHub release with the tag `Repository_v<version>` (the prefix is required by ORCA) and attach `dist/veluxtinyapi.zip`
4. ORCA: change the tag in `src/interfaces/velux_kix300/interface.py` and increase the version of the interface

## License

GPL-3.0-or-later, see `LICENSE`. Credits to nougad ([velux-cli](https://github.com/nougad/velux-cli), MIT license, see `LICENSE-velux-cli.txt`) for the api details.
