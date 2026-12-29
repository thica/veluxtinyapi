# SPDX-FileCopyrightText: 2026-present Carsten Thielepape <https://www.orca-remote.org>
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Creates dist/veluxtinyapi.zip, which has to be attached to the GitHub release.
ORCA unpacks this file into its interface folder, so it contains the folder veluxtinyapi.
"""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

oPathRoot:Path = Path(__file__).resolve().parent
oFnZip:Path    = oPathRoot / 'dist' / 'veluxtinyapi.zip'

oFnZip.parent.mkdir(exist_ok=True)
with ZipFile(oFnZip, 'w', ZIP_DEFLATED) as oZipFile:
    for oFnSource in sorted((oPathRoot / 'veluxtinyapi').glob('*.py')):
        oZipFile.write(oFnSource, f'veluxtinyapi/{oFnSource.name}')
    for uName in ('LICENSE', 'LICENSE-velux-cli.txt'):
        oZipFile.write(oPathRoot / uName, f'veluxtinyapi/{uName}')
print(f'Created {oFnZip}')
