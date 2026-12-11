
import copy
import hashlib
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime

API_URL = "https://metaradar.gg/api/v1/meta/warzone"
DATA_FILE = "data/warzone.json"
FEED_FILE = "feed.xml"
MAX_ITEMS = 50


def fetch_data():
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "CODMetaDiscord/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def load_previous():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    return None


def save_data(data):
    os.makedirs("data", exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def attachment_names(build):
    attachments = (build or {}).get("attachments") or []
    names = []

    for attachment in attachments:
        if isinstance(attachment, dict):
            names.append(
                attachment.get("name")
                or attachment.get("label")
                or str(attachment)
            )
        else:
            names.append(str(attachment))

    return names


def weapon_signature(weapon):
    build = weapon.get("build") or {}
    return {
        "rank": weapon.get("rank"),
        "tier": weapon.get("tier"),
        "tierLetter": weapon.get("tierLetter"),
        "attachments": attachment_names(build),
        "shareCode": build.get("shareCode")
    }


def load_old_items():
    if not os.path.exists(FEED_FILE):
        return []

    try:
        tree = ET.parse(FEED_FILE)
        channel = tree.getroot().find("channel")
        if channel is None:
            return []

        return [
            copy.deepcopy(item)
            for item in channel.findall("item")
        ]
    except ET.ParseError:
        return []


def make_item(weapon, changes):
    build = weapon.get("build") or {}
    attachments = attachment_names(build)
    weapon_url = weapon.get("url") or "https://metaradar.gg/"

    description = (
        f"Classement : #{weapon.get('rank', '?')} | "
        f"Tier : {weapon.get('tier', '?')} | "
        f"Configuration : {', '.join(attachments) or 'Non disponible'} | "
        f"Code : {build.get('shareCode') or 'Non disponible'} | "
        f"Fiche : {weapon_url} | Data by MetaRadar"
    )

    item = ET.Element("item")
    ET.SubElement(item, "title").text = (
        f"{weapon.get('name', 'Arme')} : {changes}"
    )
    ET.SubElement(item, "description").text = description
    ET.SubElement(item, "link").text = weapon_url

    event_id = datetime.now(timezone.utc).isoformat()
    unique = hashlib.sha256(
        f"{weapon.get('slug', '')}-{changes}-{event_id}".encode()
    ).hexdigest()

    ET.SubElement(item, "guid").text = unique
    ET.SubElement(item, "pubDate").text = format_datetime(
        datetime.now(timezone.utc)
    )

    return item


def save_feed(new_items, old_items):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = "COD Meta - Warzone"
    ET.SubElement(channel, "link").text = "https://metaradar.gg/"
    ET.SubElement(channel, "description").text = (
        "Alertes du meta Warzone. Data by MetaRadar."
    )

    for item in (new_items + old_items)[:MAX_ITEMS]:
        channel.append(item)

    ET.ElementTree(rss).write(
        FEED_FILE,
        encoding="utf-8",
        xml_declaration=True
    )


def main():
    data = fetch_data()
    previous = load_previous()
    weapons = data.get("weapons", [])

    old_items = load_old_items()
    new_items = []

    old_weapons = {}
    if previous:
        old_weapons = {
            weapon.get("slug"): weapon
            for weapon in previous.get("weapons", [])
        }

    for weapon in weapons:
        slug = weapon.get("slug")
        old = old_weapons.get(slug)

        if old is None:
            continue

        before = weapon_signature(old)
        after = weapon_signature(weapon)

        if before == after:
            continue

        differences = []

        if before["rank"] != after["rank"]:
            differences.append(
                f"rang {before['rank']} → {after['rank']}"
            )

        if before["tier"] != after["tier"]:
            differences.append(
                f"tier {before['tier']} → {after['tier']}"
            )

        if before["attachments"] != after["attachments"]:
            differences.append("configuration modifiée")

        if before["shareCode"] != after["shareCode"]:
            differences.append("code de classe modifié")

        if differences:
            new_items.append(
                make_item(weapon, ", ".join(differences))
            )

    # Première publication si le flux est vide
    if not old_items and not new_items:
        for weapon in weapons:
            if weapon.get("rank", 999) <= 10:
                new_items.append(
                    make_item(weapon, "Classement actuel")
                )

    save_feed(new_items, old_items)
    save_data(data)

    print(f"Armes analysées : {len(weapons)}")
    print(f"Nouvelles alertes : {len(new_items)}")
    print(f"Anciennes alertes conservées : {len(old_items)}")


if __name__ == "__main__":
    main()
