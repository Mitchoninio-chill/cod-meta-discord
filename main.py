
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
MAX_ALERTS = 50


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


def attachment_names(weapon):
    build = weapon.get("build") or {}
    attachments = build.get("attachments") or []
    names = []

    for attachment in attachments:
        if isinstance(attachment, dict):
            names.append(
                attachment.get("name")
                or attachment.get("title")
                or str(attachment)
            )
        else:
            names.append(str(attachment))

    return names


def signature(weapon):
    build = weapon.get("build") or {}

    return {
        "rank": weapon.get("rank"),
        "tier": weapon.get("tier"),
        "attachments": attachment_names(weapon),
        "shareCode": build.get("shareCode")
    }


def load_old_items():
    if not os.path.exists(FEED_FILE):
        return []

    try:
        tree = ET.parse(FEED_FILE)
        return [
            copy.deepcopy(item)
            for item in tree.findall("./channel/item")
        ]
    except ET.ParseError:
        return []


def make_item(weapon, changes):
    name = weapon.get("name", "Arme inconnue")
    slug = weapon.get("slug", "")
    build = weapon.get("build") or {}
    attachments = attachment_names(weapon)

    url = weapon.get("url") or (
        f"https://metaradar.gg/warzone/weapons/{slug}"
    )

    now = datetime.now(timezone.utc)
    fingerprint = json.dumps(
        [slug, signature(weapon), changes, now.isoformat()],
        ensure_ascii=False,
        sort_keys=True
    )
    guid = hashlib.sha256(
        fingerprint.encode("utf-8")
    ).hexdigest()

    description = (
        f"Arme : {name}\n"
        f"Classement : #{weapon.get('rank', '?')}\n"
        f"Tier : {weapon.get('tier', '?')}\n"
        f"Changement : {changes}\n"
        f"Accessoires : {', '.join(attachments) or 'Non disponibles'}\n"
        f"Code de configuration : "
        f"{build.get('shareCode') or 'Non disponible'}\n"
        f"Source : MetaRadar"
    )

    item = ET.Element("item")
    ET.SubElement(item, "title").text = f"{name} : {changes}"
    ET.SubElement(item, "description").text = description
    ET.SubElement(item, "link").text = url

    guid_element = ET.SubElement(item, "guid")
    guid_element.set("isPermaLink", "false")
    guid_element.text = guid

    ET.SubElement(item, "pubDate").text = format_datetime(now)

    return item


def save_feed(new_items):
    old_items = load_old_items()

    all_items = new_items + old_items
    all_items = all_items[:MAX_ALERTS]

    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = "COD Meta - Warzone"
    ET.SubElement(channel, "link").text = "https://metaradar.gg/"
    ET.SubElement(channel, "description").text = (
        "Alertes de changements du meta Warzone. Data by MetaRadar."
    )

    for item in all_items:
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
    old_weapons = {}

    if previous:
        old_weapons = {
            weapon.get("slug"): weapon
            for weapon in previous.get("weapons", [])
        }

    new_items = []

    if previous:
        for weapon in weapons:
            slug = weapon.get("slug")
            old = old_weapons.get(slug)

            if old is None:
                changes = "Nouvelle arme dans le classement"
            else:
                before = signature(old)
                after = signature(weapon)
                differences = []

                if before["rank"] != after["rank"]:
                    differences.append(
                        f"rang #{before['rank']} → #{after['rank']}"
                    )

                if before["tier"] != after["tier"]:
                    differences.append(
                        f"tier {before['tier']} → {after['tier']}"
                    )

                if before["attachments"] != after["attachments"]:
                    differences.append("configuration modifiée")

                if before["shareCode"] != after["shareCode"]:
                    differences.append("code de configuration modifié")

                changes = ", ".join(differences)

            if changes:
                new_items.append(make_item(weapon, changes))

    save_feed(new_items)
    save_data(data)

    print(f"Armes analysées : {len(weapons)}")
    print(f"Nouvelles alertes : {len(new_items)}")
    print(f"Historique conservé : {len(load_old_items())} alertes")


if __name__ == "__main__":
    main()


