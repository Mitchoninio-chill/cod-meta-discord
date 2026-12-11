
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime

API_URL = "https://metaradar.gg/api/v1/meta/warzone"
DATA_FILE = "data/warzone.json"
FEED_FILE = "feed.xml"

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

def weapon_signature(weapon):
    build = weapon.get("build") or {}
    return {
        "rank": weapon.get("rank"),
        "tier": weapon.get("tier"),
        "tierLetter": weapon.get("tierLetter"),
        "attachments": build.get("attachments", []),
        "shareCode": build.get("shareCode")
    }

def make_feed(items, updated):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "COD Meta - Warzone"
    ET.SubElement(channel, "link").text = "https://metaradar.gg/"
    ET.SubElement(channel, "description").text = (
        "Alertes de changements du meta Warzone. Data by MetaRadar."
    )

    for weapon, changes in items:
        build = weapon.get("build") or {}
        attachments = build.get("attachments") or []
        attachment_text = ", ".join(
            a.get("name", "") for a in attachments
        )

        title = f"Warzone - {weapon.get('name', 'Arme')} : {changes}"
        description = (
            f"Classement : #{weapon.get('rank', '?')} | "
            f"Tier : {weapon.get('tier', '?')}<br/>"
            f"Configuration : {attachment_text or 'Non disponible'}<br/>"
            f"Code : {build.get('shareCode') or 'Non disponible'}<br/>"
            f'<a href="{weapon.get("url", "https://metaradar.gg/")}">'
            "Voir la fiche de l'arme</a><br/>"
            '<a href="https://metaradar.gg/">Data by MetaRadar</a>'
        )

        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "description").text = description
        ET.SubElement(item, "link").text = weapon.get(
            "url", "https://metaradar.gg/"
        )
        ET.SubElement(item, "guid").text = (
            weapon.get("url", weapon.get("name", "weapon"))
            + "?rank=" + str(weapon.get("rank", ""))
            + "&updated=" + str(updated)
        )
        ET.SubElement(item, "pubDate").text = format_datetime(
            datetime.now(timezone.utc)
        )

    ET.ElementTree(rss).write(
        FEED_FILE, encoding="utf-8", xml_declaration=True
    )

def main():
    data = fetch_data()
    previous = load_previous()
    weapons = data.get("weapons", [])
    changes = []

    old_weapons = {}
    if previous:
        old_weapons = {
            w.get("slug"): w for w in previous.get("weapons", [])
        }

    for weapon in weapons:
        slug = weapon.get("slug")
        old = old_weapons.get(slug)

        if old is None:
            if previous is None and weapon.get("rank", 999) <= 10:
                changes.append((weapon, "Nouvelle entrée dans le Top 10"))
            continue

        before = weapon_signature(old)
        after = weapon_signature(weapon)

        if before != after:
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

            changes.append((weapon, ", ".join(differences)))

    make_feed(changes, data.get("updatedAt", "unknown"))
    save_data(data)

    print(f"Armes analysées : {len(weapons)}")
    print(f"Changements détectés : {len(changes)}")

if __name__ == "__main__":
    main()
