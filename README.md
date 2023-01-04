Tiny api to control Velux shutter using the Velux Active KIX 300

A short example

```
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

The module has a very simple command line interface wich expects four parameter

python3 veluxtinyapi.py USERNAME PASSWORD MODULENAME STATE