from urllib import request
from urllib.error import HTTPError

from FileHandler import get_version

try:
    page = request.urlopen("https://raw.githubusercontent.com/Marvin-Klinger/EvoProbeSoftware/refs/heads/main/version.txt")
    newest_version = page.read().decode("UTF-8")
    print(type(newest_version))
    local_version = get_version()
    if local_version != newest_version:
        print("There is a newer version available!")
        print(f"odl: {local_version} | new: {newest_version}")
except HTTPError:
    print(f"couldn't read version from web")
