"""Install the pinned Pyright and private Node runtime from npm without running npm scripts."""
from pathlib import Path
import base64
import hashlib
import io
import tarfile
import urllib.request

PACKAGES = {
    "node-win-x64":("24.24.0","3ZX45wc1m2tT3N/wBIqR2WlsmrdjJXJmjx99iR8PeYEdf0ZnYdSGPXITCanxm9fWG9fGSvi7YePeBhoiM4lqvw=="),
    "pyright":("1.1.414","FPZZb51jepDX4eP7TEYDeNFtmE3WgwkkEcJpvH3/QmUSsj0EAy3LXu+xB4T/FWDejtsXlCfFr/rbWFjwuwuXww=="),
}


def install():
    root=Path(__file__).resolve().parent/"tools"
    for package,(version,digest) in PACKAGES.items():
        print(f"Installing {package} {version}")
        url=f"https://registry.npmjs.org/{package}/-/{package}-{version}.tgz"
        with urllib.request.urlopen(url,timeout=90) as response:
            data=response.read()
        if hashlib.sha512(data).digest()!=base64.b64decode(digest):
            raise ValueError(f"{package} digest mismatch")
        with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.startswith("package/"):
                    continue
                path=root/package/member.name[len("package/"):]
                if not path.resolve().is_relative_to(root.resolve()) or path.suffix==".map":
                    continue
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(archive.extractfile(member).read())
    with urllib.request.urlopen("https://raw.githubusercontent.com/nodejs/node/v24.24.0/LICENSE",timeout=30) as f:
        (root/"node-win-x64/LICENSE.txt").write_bytes(f.read())


if __name__=="__main__":
    install()
