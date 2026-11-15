from urllib import request
from urllib.error import HTTPError

from FileHandler import get_version

try:
    page = request.urlopen("https://raw.githubusercontent.com/Marvin-Klinger/EvoProbeSoftware/refs/heads/main/version.txt")
    newest_version = page.read().decode("UTF-8").strip()
    local_version = get_version()
    if local_version != newest_version:
        print("There is a newer version available!")
        print(f"odl: {local_version} | new: {newest_version}")
    else:
        print("Your Software is up to date! :)")
        print(f"Version: {local_version}")
except HTTPError as e:
    print(f"couldn't read version from web")
    print(e)
