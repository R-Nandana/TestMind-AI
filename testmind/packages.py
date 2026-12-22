"""Build downloadable source-based desktop bundle and installable VSIX from repository files."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
import json

BASE=Path(__file__).resolve().parent
def desktop_zip():
    b=BytesIO()
    with ZipFile(b,'w',ZIP_DEFLATED) as z:
        for name in ('__init__.py','analyzer.py','monitor.py','ml.py'):
            z.write(BASE/name,'testmind/'+name)
        for name in ('__init__.py','main.py'):
            z.write(BASE/'desktop'/name,'testmind/desktop/'+name)
        for name,dest in [('launcher.bat','Start TestMind.bat'),('README.txt','README.txt'),('requirements-ml.txt','requirements-ml.txt')]:
            z.write(BASE/'desktop'/name,dest)
    return b.getvalue()
def extension_vsix():
    b=BytesIO()
    manifest=json.loads((BASE/'extension/package.json').read_text())
    with ZipFile(b,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="json" ContentType="application/json"/><Default Extension="js" ContentType="application/javascript"/><Default Extension="py" ContentType="text/plain"/><Default Extension="md" ContentType="text/markdown"/><Default Extension="vsixmanifest" ContentType="text/xml"/></Types>''')
        z.writestr('extension.vsixmanifest',f'''<?xml version="1.0" encoding="utf-8"?><PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011"><Metadata><Identity Id="{manifest['name']}" Version="{manifest['version']}" Language="en-US" Publisher="{manifest['publisher']}"/><DisplayName>{manifest['displayName']}</DisplayName><Description xml:space="preserve">{manifest['description']}</Description><Categories>Linters,Other</Categories><Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="{manifest['engines']['vscode']}"/><Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="workspace"/></Properties></Metadata><Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/><Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/><Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/></Assets></PackageManifest>''')
        for name in ('package.json','extension.js','bridge.py','README.md'):
            z.write(BASE/'extension'/name,'extension/'+name)
        for name in ('__init__.py','analyzer.py','monitor.py'):
            z.write(BASE/name,'extension/testmind/'+name)
    return b.getvalue()
