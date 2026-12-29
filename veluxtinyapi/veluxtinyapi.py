"""
Tiny api to control Velux shutter by Velux KIX300

A short example

oVelux = cVelux()
oVelux.bVerbose = False             # Can be True or False
oVelux.bRaiseExceptions = True      # Flag if you want exceptions, or just True/False as return values

if oVelux.Logon(uUserName="name@mail.com",uPassword="mypassword"):
            oVelux.SetState(uModuleName="shuttername",uState="20") #Short form
            oVelux.SetState(uHomeName="myhomename",uRoomName="myroomname", uModuleName="shuttername", uState="down") # detailed form

Credits to nougad (github nougad/velux-cli) for the api details

"""

from __future__     import annotations

import sys
from typing         import Dict, List, Union, cast, Any, Optional
from collections    import OrderedDict
from enum           import Enum, auto

import requests
import json
import pprint
import logging


def ToPosition(uState:str) -> int:
    """
    converts a numeric state into a position

    :param uState: The state as a string, eg "20"
    :return: The position between 0 and 100
    :raises ValueError, OverflowError: If the state is not numeric
    """
    return max(min(100, int(float(uState))), 0)


def MaskSecret(uSecret:str) -> str:
    """ Returns a secret in a form, which can be logged """
    return f"{uSecret[:4]}***" if len(uSecret) > 8 else "***"


def ToDic(uString:Union[str,Dict]) -> Dict[Any,Any]:
    """
    converts a (unicode) string into a dict

    :rtype: dict
    :param uString: The string representation of a dict
    :return: The dict
    """

    if uString=='' or uString=='{}':
        return {}

    try:
        try:
            return cast(Dict[Any,Any],json.loads(uString))
        except:
            return cast(Dict[Any,Any],json.loads(uString.replace('"',"'")))
    except Exception as e:
        raise Exception(f"Invalid dictionary: {str(e)}")

class cVelux:
    """
    Main API Class
    As a minimum you need your credentials (email and password and the name of the shutter
    """

    class eErrorCode(Enum):
        """
        enumerate Error Codes
        """
        OK                      = 0
        API_ERROR_LOGON         = auto()
        GENERIC_ERROR_LOGON     = auto()
        ERROR_NOT_LOGGEDIN      = auto()
        API_ERROR_GETHOMES      = auto()
        GENERIC_ERROR_GETHOMES  = auto()
        API_ERROR_SETSTATE      = auto()
        GENERIC_ERROR_GETSTATE  = auto()
        GENERIC_ERROR_SETSTATE  = auto()
        ERROR_MODULE_NOTFOUND   = auto()
        STATE_VALUE_WRONG       = auto()

    class cVeluxModule:
        """
        helper class to define and dump velux module
        """

        def __init__(self, oVelux:cVelux):
            self.oVelux:cVelux          = oVelux
            self.uName:str              = ""
            self.uType:str              = ""
            self.uId:str                = ""
            self.uRoomId:str            = ""
            self.uBridge:str            = ""
            self.iCurrentPosition:int   = -1
            self.iTargetPosition:int    = -1
            self.bSilent:bool           = False
            self.bReachable:bool        = False
            self.bBatteryState:str      = "unknown"
            self.uVeluxType             = "unknown"

        def Parse(self, dResModule:Dict) -> None:
            """
            Parses the module values
            """
            self.uId     = dResModule["id"]
            self.uName   = dResModule.get("name", self.uId)
            self.uType   = dResModule.get("type", "")
            self.uBridge = dResModule["bridge"]
            self.uRoomId = dResModule.get("room_id", "")

        def ParseStatus(self, dResModule: Dict) -> None:
            """
            Parses the module current status
            Not all modules have all values, eg switches and sensors do not have a position
            """
            self.iCurrentPosition = dResModule.get("current_position", -1)
            self.iTargetPosition  = dResModule.get("target_position", -1)
            self.bSilent          = dResModule.get("silent", False)
            self.bReachable       = dResModule.get("reachable", False)
            self.bBatteryState    = dResModule.get("battery_state", "unknown")
            self.uVeluxType       = dResModule.get("velux_type", "unknown")

        def Dump(self) -> None:
            """
            Dumps a velux module (independent of the verbose state)
            """
            print (f"   Module: {self.uName} Type:{self.uType}: Id:{self.uId} RoomID: {self.uRoomId} Bridge {self.uBridge}")

    class cVeluxRoom:
        """
        helper class to define and dump velux room
        """
        def __init__(self, oVelux:cVelux):
            self.oVelux:cVelux  = oVelux
            self.uName:str      = ""
            self.uType:str      = ""
            self.uId:str        = ""
            self.dModules: OrderedDict[str,cVelux.cVeluxModule] = OrderedDict()

        def Parse(self, dResRoom: Dict) -> None:
            """
            Parses the Room values
            """
            self.uName         = dResRoom["name"]
            self.uId           = dResRoom["id"]
            self.uType         = dResRoom["type"]

        def AddModules(self) -> None:
            """
            Adds modules, which belongs to that room , to the room
            """
            oHome:cVelux.cVeluxHome
            oModule:cVelux.cVeluxModule
            for oHome in self.oVelux.dHomes.values():
                for oModule in oHome.dModules.values():
                    if oModule.uRoomId == self.uId:
                        self.dModules[oModule.uName.lower()] = oModule

        def Dump(self) -> None:
            """
            Dumps a velux room (independent of the verbose state)
            """
            oModule: cVelux.cVeluxModule
            print (f"  Room: {self.uName} Type:{self.uType}: Id:{self.uId}")
            for oModule in self.dModules.values():
                oModule.Dump()

    class cVeluxHome:
        """
        Dumps a velux home (independent of the verbose state)
        """
        def __init__(self, oVelux:cVelux):
            self.oVelux:cVelux      = oVelux
            self.uName:str          = ""
            self.uId:str            = ""
            self.dRooms:   OrderedDict[str,cVelux.cVeluxRoom] = OrderedDict()       # key is name
            self.dModules: OrderedDict[str,cVelux.cVeluxModule] = OrderedDict()     # keys are ID and Name
            self.dResponse:Dict

        def Parse(self, dResHome:Dict) -> None:
            """
            Parses the Home values
            """

            dResModule:Dict
            dResRoom: Dict
            oModule:cVelux.cVeluxModule

            self.dResponse = dResHome
            self.uName = dResHome["name"]
            self.uId   = dResHome["id"]
            self.oVelux.vPrint(f"Found Home:{self.uName} Id:{self.uId}")
            self.oVelux.dHomes[self.uName.lower()] = self
            self.oVelux.dHomes[self.uId] = self

            # Get all Modules (For all rooms)
            for dResModule in dResHome.get('modules', []):
                # first entry is the bridge itself, so we skip it
                if "bridge" in dResModule:
                    oModule = cVelux.cVeluxModule(self.oVelux)
                    oModule.Parse(dResModule)
                    self.dModules[oModule.uId] = oModule
                    self.dModules[oModule.uName.lower()] = oModule

            for dResRoom in dResHome.get('rooms', []):
                oRoom = cVelux.cVeluxRoom(self.oVelux)
                oRoom.Parse(dResRoom)
                oRoom.AddModules()
                self.dRooms[oRoom.uName.lower()] = oRoom
                self.oVelux.vPrint(f"Found Room:{self.uName}:{oRoom.uName} Id:{oRoom.uId}")

        def Dump(self) -> None:
            """
            Dumps a velux home (independent of the verbose state)
            """
            oRoom:cVelux.cVeluxRoom
            print(f" Home: {self.uName} Id:{self.uId}")
            for oRoom in self.dRooms.values():
                oRoom.Dump()

    class cVeluxToken:
        """
        Manages the Velux tokens
        """

        def __init__(self, oVelux:cVelux):
            self.oVelux:cVelux  = oVelux
            self.uTokenAccess:str = ''
            self.uTokenRefresh:str = ''
            self.aScope:List = []
            self.iExpiresIn:int = 0
            self.iExpireIn:int = 0

        def Parse(self, dTokenData:Dict) -> None:
            """
            Parses the token values
            """

            self.uTokenAccess                       = dTokenData["access_token"]
            self.uTokenRefresh                      = dTokenData["refresh_token"]
            self.aScope                             = dTokenData.get("scope", [])
            self.iExpiresIn                         = dTokenData.get("expires_in", 0)
            self.iExpireIn                          = dTokenData.get("expire_in", 0)
            self.oVelux.dHeaders["Authorization"]   = f"Bearer {self.uTokenAccess}"

            self.oVelux.vPrint(f"Logon: Access  Token:{MaskSecret(self.uTokenAccess)}")
            self.oVelux.vPrint(f"Logon: Refresh Token:{MaskSecret(self.uTokenRefresh)}")

    def __init__(self):
        self.uClientId: str                 = "5931426da127d981e76bdd3f"
        self.uClientSecret: str             = "6ae2d89d15e767ae5c56b456b452d319"
        self.uHost: str                     = "https://app.velux-active.com"
        self.fTimeOut:float                 = 10.0          # Timeout for a single request in seconds
        self.bVerbose:bool                  = False
        self.bRaiseExceptions:bool          = False
        self.oLogger:logging.Logger         = logging.getLogger()
        self.oPrint:pprint.PrettyPrinter    = pprint.PrettyPrinter(indent=2, width=160)
        self.uCachedUserName:str            = ""
        self.uCachedPassword:str            = ""

        self.uErrText: str
        self.eErrCode: cVelux.eErrorCode
        self.oToken: cVelux.cVeluxToken
        self.dHomes: OrderedDict[str,cVelux.cVeluxHome]
        self.dRawHomesData:Dict
        self.dRawHomeStatusData: Dict
        self.dHeaders:Dict
        self.InitVars()

    def InitVars(self):
        """
        Initialize / Resets all session variables
        """

        self.uErrText                       = u''
        self.eErrCode                       = cVelux.eErrorCode.OK
        self.oToken                         = cVelux.cVeluxToken(self)
        self.dHomes                         = OrderedDict()
        self.dRawHomesData                  = {}
        self.dRawHomeStatusData             = {}
        self.dHeaders                       = { "Authorization": "Bearer " ,
                                                "Content-Type": "application/json; charset=utf-8" }

    def vPrint(self, uText:str) -> None:
        """
        print a verbose message
        """
        if self.bVerbose:
            self.oLogger.info(f"Velux: {uText}")

    def vxPrint(self, uText:str):
        """
        print an extended verbose message
        """

        if self.bVerbose:
            self.oLogger.debug(f"Velux: {uText}")

    def ClearError(self):
        """
        Resets the error codes
        """
        self.SetError(uErrText='', eErrCode=cVelux.eErrorCode.OK)

    def SetError(self,*, eErrCode: cVelux.eErrorCode, uErrText: str):
        """
        Sets the error codes
        """
        self.uErrText = uErrText
        self.eErrCode = eErrCode

    def HandleError(self,*, eErrCode: cVelux.eErrorCode, uErrText: str) -> bool:
        """
        Manages errors and raise Exceptions in wanted
        """
        self.SetError(uErrText=uErrText, eErrCode=eErrCode)
        self.vxPrint(uText=uErrText)
        if self.bRaiseExceptions:
            raise Exception(uErrText)
        return False

    def Dump(self):
        """
        Dumps a velux setup (independent of the verbose state)
        """
        oHome: cVelux.cVeluxHome
        print ("Dumping Velux Data...")
        print (f"Token:{MaskSecret(self.oToken.uTokenAccess)}")
        for oHome in self.dHomes.values():
            oHome.Dump()

    def Post(self,*,uUrl:str, dData:Optional[Dict]=None) -> requests.Response:
        """
        Sends a request to the velux cloud
        The access token expires after some hours, in this case a new logon is done and the request is repeated once
        """
        oResponse:requests.Response = requests.post(uUrl, json=dData, headers=self.dHeaders, timeout=self.fTimeOut)
        if oResponse.status_code in (401, 403) and self.uCachedUserName != "":
            self.vPrint("Access denied, the token might be expired: new logon")
            if self.Logon():
                oResponse = requests.post(uUrl, json=dData, headers=self.dHeaders, timeout=self.fTimeOut)
        return oResponse

    def Logon(self,*,uUserName:str="", uPassword:str="") ->bool:
        """
        Logon into the velux cloud
        Returns True if successfully or False
        """
        self.ClearError()
        dResponse: Dict
        dData: Dict
        uApi: str = "/oauth2/token"
        uUrl: str = f"{self.uHost}{uApi}"

        if uUserName!="":
            self.uCachedUserName:str            = uUserName
        if uPassword!="":
            self.uCachedPassword:str            = uPassword

        try:
            dData = {
                    'grant_type': 'password',
                    'client_id': self.uClientId,
                    'client_secret': self.uClientSecret,
                    'username': self.uCachedUserName,
                    'password': self.uCachedPassword,
                    'user_prefix': 'velux'
                    }

            oResponse = requests.post(uUrl, data=dData, timeout=self.fTimeOut)
            if oResponse.status_code == 200:
                dResponse = ToDic(oResponse.text)
                self.vxPrint(f"Logon returned: {', '.join(dResponse)}")
                self.oToken.Parse(dResponse)
            else:
                return self.HandleError(uErrText=f"Logon: API Error or wrong credentials {oResponse.text}", eErrCode=cVelux.eErrorCode.API_ERROR_LOGON)
        except Exception as e:
            return self.HandleError(uErrText=f"Generic Error on Logon: {str(e)}", eErrCode=cVelux.eErrorCode.GENERIC_ERROR_LOGON)
        return True

    def GetHomes(self)->bool:
        """
        Get all data for the user (Homes/Rooms/Modules)
        Either raises an Exception or returns True
        """
        self.ClearError()
        dResHome:Dict
        dData: Dict

        uApi: str = "/api/homesdata"
        uUrl: str = f"{self.uHost}{uApi}"

        if self.oToken.uTokenAccess == "":
            return self.HandleError(uErrText="Not logged in", eErrCode=cVelux.eErrorCode.ERROR_NOT_LOGGEDIN)

        try:
            oResponse = self.Post(uUrl=uUrl)
            if oResponse.status_code == 200:
                self.dRawHomesData = ToDic(oResponse.text)
                self.vxPrint("Gethomes returned:")
                self.vxPrint(self.oPrint.pformat(self.dRawHomesData))

                for dResHome in self.dRawHomesData["body"]["homes"]:
                    oHome = self.cVeluxHome(self)
                    oHome.Parse(dResHome)
                    self.GetHomeStatus(oHome.uId)
            else:
                return self.HandleError(uErrText=f"GetHomes: API Error {oResponse.text}", eErrCode=cVelux.eErrorCode.API_ERROR_GETHOMES)
        except Exception as e:
            return self.HandleError(uErrText=f"Generic Error on GetHomes: {str(e)}", eErrCode=cVelux.eErrorCode.GENERIC_ERROR_GETHOMES)
        return True

    def GetHomeStatus(self, uHomeID='')->bool:
        """
        Get the status data for all modules of a specific home
        Either raises an Exception or returns True
        """
        self.ClearError()
        dResHome:Dict
        dData: Dict
        oModule: Optional[cVelux.cVeluxModule]

        uApi: str = "/syncapi/v1/homestatus"
        uUrl: str = f"{self.uHost}{uApi}"

        if self.oToken.uTokenAccess == "":
            return self.HandleError(uErrText="Not logged in", eErrCode=cVelux.eErrorCode.ERROR_NOT_LOGGEDIN)

        try:

            if uHomeID == '':
                uHomeID = self.dHomes[list(self.dHomes)[0]].uId

            dData = {
                        "home":
                        {
                        "id": uHomeID,
                        }
                    }

            oResponse = self.Post(uUrl=uUrl, dData=dData)
            if oResponse.status_code == 200:
                self.dRawHomeStatusData[uHomeID] = ToDic(oResponse.text)
                self.vxPrint("GethomeStatus returned:")
                self.vxPrint(self.oPrint.pformat(self.dRawHomeStatusData))
                for dModule in self.dRawHomeStatusData[uHomeID]['body']['home']['modules']:
                    oModule = self.dHomes[uHomeID].dModules.get(dModule['id'])
                    if oModule is not None:
                        oModule.ParseStatus(dModule)
                return True
            else:
                return self.HandleError(uErrText=f"GetHomeStatus: API Error {oResponse.text}", eErrCode=cVelux.eErrorCode.API_ERROR_GETHOMES)
        except Exception as e:
            return self.HandleError(uErrText=f"Generic Error on GetHomeStatus: {str(e)}", eErrCode=cVelux.eErrorCode.GENERIC_ERROR_GETHOMES)


    def FindModule (self,*, uHomeName:str="", uRoomName:str="", uModuleName:str)->tuple[Optional[cVeluxHome],Optional[cVelux.cVeluxRoom],Optional[cVelux.cVeluxModule]]:
        """
        Finds a velux module by name

        uHomeName and uRoomName are optional and can be used independently of each other
        If not given, the module will be searched in all homes / all rooms
        """

        aHomes:List[cVelux.cVeluxHome]
        oHome:cVelux.cVeluxHome
        oRoom:Optional[cVelux.cVeluxRoom]
        oModule:Optional[cVelux.cVeluxModule]

        if uHomeName == "":
            aHomes = list(self.dHomes.values())
        elif uHomeName.lower() in self.dHomes:
            aHomes = [self.dHomes[uHomeName.lower()]]
        else:
            aHomes = []

        for oHome in aHomes:
            oRoom   = None
            oModule = None
            if uRoomName == "":
                oModule = oHome.dModules.get(uModuleName.lower())
            else:
                oRoom = oHome.dRooms.get(uRoomName.lower())
                if oRoom is not None:
                    oModule = oRoom.dModules.get(uModuleName.lower())
            if oModule is not None:
                return oHome,oRoom,oModule

        return None,None,None

    def SetState(self,*, uHomeName:str="", uRoomName:str="", uModuleName:str, uState:str)->bool:
        """
        Sets the state/position for a shutter)
        uState can be "open","opened" "close", "closed", or a percentage level "0" to "100" as a string

        uHomeName and uRoomName are optional
        If not given, the module will be searched in all homes / all rooms
        """

        dResponse: Dict
        dData: Dict
        uApi: str = "/syncapi/v1/setstate"
        uUrl: str = f"{self.uHost}{uApi}"
        oModule:Optional[cVelux.cVeluxModule]
        oHome:Optional[cVelux.cVeluxHome]
        oRoom:Optional[cVelux.cVeluxRoom]
        iPosition:int

        dPositions = {  "close":0,
                        "closed":0,
                        "down":0,
                        "open": 100,
                        "opened": 100,
                        "up": 100}

        self.ClearError()

        try:

            if len(self.dHomes)==0 and not self.GetHomes():
                return False

            uState = str(uState).strip().lower()

            oHome,oRoom,oModule = self.FindModule(uHomeName=uHomeName, uRoomName=uRoomName, uModuleName=uModuleName)
            if oModule is None:
                return self.HandleError(uErrText=f"SetState: Module '{uModuleName}' not found", eErrCode=cVelux.eErrorCode.ERROR_MODULE_NOTFOUND)

            try:
                if uState in dPositions:
                    iPosition = dPositions[uState]
                else:
                    iPosition = ToPosition(uState)
            except (ValueError, OverflowError) as e:
                return self.HandleError(uErrText= f"SetState: State unknown or not numeric: {uState} [{e}]", eErrCode=cVelux.eErrorCode.STATE_VALUE_WRONG)

            dData = {
                        "home":
                        {
                        "id": oHome.uId,
                        "modules":  [
                                        {
                                        "bridge": oModule.uBridge,
                                        "id": oModule.uId,
                                        "target_position": iPosition,
                                        }
                                    ]
                        }
                    }


            oResponse = self.Post(uUrl=uUrl, dData=dData)
            if oResponse.status_code == 200:
                dResponse = ToDic(oResponse.text)
                self.vxPrint("SetState returned:")
                self.vxPrint(self.oPrint.pformat(dResponse))
                self.vPrint(f"Setstate successfully")
            else:
                return self.HandleError(uErrText= f"SetState: API Error {oResponse.text}", eErrCode=cVelux.eErrorCode.API_ERROR_SETSTATE)
        except Exception as e:
            return self.HandleError(uErrText=f"Generic Error on SetState: {str(e)}", eErrCode=cVelux.eErrorCode.GENERIC_ERROR_SETSTATE)
        return True

    def GetState(self,*, uHomeName:str="", uRoomName:str="", uModuleName:str)->int:
        """
        Gets the state/position for a shutter
        uHomeName and uRoomName are optional
        If not given, the module will be searched in all homes / all rooms
        returns the current shutter position (0 to 100) or -1 on error
        This always return the status after the last logon or the last GetHomes, so use Refresh to get updated data
        Keep in mind, if the shutter is still in motion , it returns the current shutter position and not the target shutter position
        """

        self.ClearError()

        try:

            if len(self.dHomes)==0 and not self.GetHomes():
                return -1

            oHome,oRoom,oModule = self.FindModule(uHomeName=uHomeName, uRoomName=uRoomName, uModuleName=uModuleName)
            if oModule is None:
                self.HandleError(uErrText=f"GetState: Module '{uModuleName}' not found", eErrCode=cVelux.eErrorCode.ERROR_MODULE_NOTFOUND)
                return -1
            return oModule.iCurrentPosition

        except Exception as e:
            self.HandleError(uErrText=f"Generic Error on GetState: {str(e)}", eErrCode=cVelux.eErrorCode.GENERIC_ERROR_GETSTATE)
            return -1

    def Reset(self)->bool:
        """
        Refreshes all Velux values including all module values
        In fact, it resets all data , re-logons and fetched all data from scratch
        For a simple refresh, use the GetHomeStatus function
        """

        self.InitVars()
        if self.Logon(uUserName="",uPassword=""):
            return self.GetHomes()
        return False


def main() -> int:
    """
    Command line interface
    Returns the exit code: 0 if the state has been set, otherwise 1
    """
    if len(sys.argv) != 5:
        print ("usage: veluxtinyapi USERNAME PASSWORD MODULENAME STATE")
        return 1

    uUserName, uPassword, uModule, uPosition = sys.argv[1:5]

    oVelux = cVelux()
    oVelux.bVerbose = True
    oVelux.oLogger.setLevel(logging.DEBUG)
    oVelux.oLogger.addHandler(logging.StreamHandler())

    if oVelux.Logon(uUserName=uUserName,uPassword=uPassword) and oVelux.SetState(uModuleName=uModule,uState=uPosition):
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
