
import json
import os
import hashlib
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


def get_attachments(weapon):
    build = weapon.get("build") or {}
    attachments = build.get("attachments") or []
    names = []

    for attachment in attachments:
        if isinstance(attachment, dict):
            names.append(
                attachment.get("name")
                or attachment.get("label")
                or "Accessoire"
            )
        else:
            names.append(str(attachment))

    return names


def signature(weapon):
    build = weapon.get("build") or {}
    return {
        "rank": weapon.get("rank"),
        "tier": weapon.get("tier"),
        "tierLetter": weapon.get("tierLetter"),
        "attachments": get_attachments(weapon),
        "shareCode": build.get("shareCode")
    }


def create_description(weapons):
    lines = [
        "<b>TOP 10 - META WARZONE</b>",
        "Données : MetaRadar",
        ""
    ]

    for weapon in sorted(
        weapons,
        key=lambda w: w.get("rank", 999)
    ):
        rank = weapon.get("rank", "?")
        name = weapon.get("name", "Arme")
        tier = weapon.get("tier", "?")
        attachments = get_attachments(weapon)
        build = weapon.get("build") or {}
        code = build.get("shareCode") or "Non disponible"
        url = weapon.get("url") or "https://metaradar.gg/"

        lines.append(
            f"<b>#{rank} - {name}</b> ({tier})<br/>"
            f"Accessoires : {', '.join(attachments) or 'Non disponibles'}<br/>"
            f"Code : {code}<br/>"
            f'<a href="{url}">Voir la fiche</a><br/>'
        )

    lines.append('<a href="https://metaradar.gg/">Source : MetaRadar</a>')
    return "<br/>".join(lines)


def make_feed(weapons):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = "COD Meta - Warzone Top 10"
    ET.SubElement(channel, "link").text = "https://metaradar.gg/"
    ET.SubElement(channel, "description").text = (
        "Top 10 des armes Warzone et leurs configurations. Data by MetaRadar."
    )

    top_weapons = [
        weapon for weapon in weapons
        if weapon.get("rank", 999) <= 10
    ]

    description = create_description(top_weapons)

    content = json.dumps(
        [
            {
                "slug": weapon.get("slug"),
                "signature": signature(weapon)
            }
            for weapon in sorted(
                top_weapons,
                key=lambda w: w.get("rank", 999)
            )
        ],
        ensure_ascii=False,
        sort_keys=True
    )

    guid = hashlib.sha256(content.encode("utf-8")).hexdigest()

    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = (
        "COD Warzone - Top 10 des armes et configurations"
    )
    ET.SubElement(item, "description").text = description
    ET.SubElement(item, "link").text = "https://metaradar.gg/"
    ET.SubElement(item, "guid").text = guid
    ET.SubElement(item, "pubDate").text = format_datetime(
        datetime.now(timezone.utc)
    )

    ET.ElementTree(rss).write(
        FEED_FILE,
        encoding="utf-8",
        xml_declaration=True
    )

    return len(top_weapons)


def main():
    data = fetch_data()
    weapons = data.get("weapons", [])

    previous = load_previous()
    previous_weapons = {}

    if previous:
        previous_weapons = {
            weapon.get("slug"): signature(weapon)
            for weapon in previous.get("weapons", [])
        }

    changed = False

    for weapon in weapons:
        slug = weapon.get("slug")
        if slug not in previous_weapons:
            changed = True
        elif previous_weapons[slug] != signature(weapon):
            changed = True

    count = make_feed(weapons)
    save_data(data)

    print(f"Armes publiées dans le Top 10 : {count}")
    print(f"Modification détectée : {'Oui' if changed else 'Non'}")
    print("Flux RSS Top 10 généré avec succès.")


if __name__ == "__main__":
    main()
