
import json
import os
import hashlib
import urllib.request
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import format_datetime


API_BASE = "https://metaradar.gg/api/v1/meta/"

GAMES = {
    "warzone": {
        "name": "Warzone",
        "feed": "feed.xml",
        "data": "data/warzone.json",
        "channel_title": "COD Meta - Warzone",
        "normal_title": "COD Warzone - Top 10 des armes et configurations"
    },
    "modernwarfare4": {
        "name": "Modern Warfare 4 Multijoueur",
        "feed": "feed-mw4.xml",
        "data": "data/modernwarfare4.json",
        "channel_title": "COD Meta - Multijoueur",
        "normal_title": "🔫 Modern Warfare 4 - Top 10 Multijoueur"
    },
    "blackops7": {
        "name": "Black Ops 7 Multijoueur",
        "feed": "feed-bo7.xml",
        "data": "data/blackops7.json",
        "channel_title": "COD Meta - Multijoueur",
        "normal_title": "🔫 Black Ops 7 - Top 10 Multijoueur"
    }
}


def fetch_data(game_slug):
    url = API_BASE + game_slug

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "CODMetaDiscord/2.0"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    if not isinstance(data.get("weapons"), list):
        raise ValueError(
            f"Données d'armes invalides pour {game_slug}"
        )

    return data


def load_previous(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)

    return None


def save_data(data, path):
    os.makedirs("data", exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )


def rank_value(weapon):
    try:
        return int(weapon.get("rank") or 999)
    except (ValueError, TypeError):
        return 999


def weapon_id(weapon):
    return weapon.get("slug") or weapon.get("name") or "unknown"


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


def get_top_weapons(data):
    return sorted(
        [
            weapon for weapon in data.get("weapons", [])
            if rank_value(weapon) <= 10
        ],
        key=rank_value
    )


def detect_changes(current, previous):
    if previous is None:
        return []

    old_weapons = {
        weapon_id(weapon): weapon
        for weapon in get_top_weapons(previous)
    }

    new_weapons = {
        weapon_id(weapon): weapon
        for weapon in current
    }

    alerts = []

    for key, weapon in new_weapons.items():
        name = weapon.get("name", "Arme")

        if key not in old_weapons:
            alerts.append(
                f"🆕 {name} entre dans le Top 10"
            )
            continue

        old = old_weapons[key]

        if signature(old) == signature(weapon):
            continue

        change = weapon.get("change")

        if change == "buff":
            message = f"⬆️ BUFF détecté : {name}"

        elif change == "nerf":
            message = f"⬇️ NERF détecté : {name}"

        elif change == "adjusted":
            message = f"🔧 Arme ajustée : {name}"

        elif old.get("rank") != weapon.get("rank"):
            message = (
                f"📊 Classement modifié : {name} "
                f"(#{old.get('rank')} → #{weapon.get('rank')})"
            )

        else:
            message = (
                f"🔄 Configuration modifiée : {name}"
            )

        alerts.append(message)

    for key, weapon in old_weapons.items():
        if key not in new_weapons:
            name = weapon.get("name", "Arme")

            alerts.append(
                f"❌ {name} sort du Top 10"
            )

    return alerts


def create_description(game_name, weapons, alerts, page_url):
    lines = [
        f"<b>TOP 10 - META {game_name.upper()}</b>",
        '<a href="https://metaradar.gg/">Source : MetaRadar</a>',
        ""
    ]

    if alerts:
        lines.extend([
            "<b>🚨 CHANGEMENTS DE META DÉTECTÉS</b>",
            *alerts,
            ""
        ])

    for weapon in weapons:
        rank = weapon.get("rank", "?")
        name = weapon.get("name", "Arme")
        tier = weapon.get("tier", "?")

        attachments = get_attachments(weapon)

        build = weapon.get("build") or {}
        code = build.get("shareCode") or "Non disponible"

        url = weapon.get("url") or page_url

        lines.append(
            f'<b>#{rank} - <a href="{url}">{name}</a></b> ({tier})<br/>'
            f"Accessoires : "
            f"{', '.join(attachments) or 'Non disponibles'}<br/>"
            f"Code : {code}<br/>"
        )

    lines.append(
        '<a href="https://metaradar.gg/">Data by MetaRadar</a>'
    )

    return "<br/>".join(lines)


def make_feed(game_slug, config, data, previous):
    weapons = get_top_weapons(data)

    alerts = detect_changes(
        weapons,
        previous
    )

    game_info = data.get("game") or {}
    page_url = game_info.get("url") or "https://metaradar.gg/"

    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = (
        config["channel_title"]
    )

    ET.SubElement(channel, "link").text = page_url

    ET.SubElement(channel, "description").text = (
        f"Top 10 des armes et configurations - "
        f"{config['name']}. Data by MetaRadar."
    )

    content = json.dumps(
        [
            {
                "slug": weapon_id(weapon),
                "signature": signature(weapon)
            }
            for weapon in weapons
        ],
        ensure_ascii=False,
        sort_keys=True
    )

    guid = hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()

    if alerts:
        title = f"🚨 {config['name']} - META MODIFIÉE"
    else:
        title = config["normal_title"]

    item = ET.SubElement(channel, "item")

    ET.SubElement(item, "title").text = title

    ET.SubElement(item, "description").text = (
        create_description(
            config["name"],
            weapons,
            alerts,
            page_url
        )
    )

    ET.SubElement(item, "link").text = page_url

    ET.SubElement(
        item,
        "guid",
        isPermaLink="false"
    ).text = guid

    ET.SubElement(item, "pubDate").text = (
        format_datetime(datetime.now(timezone.utc))
    )

    ET.ElementTree(rss).write(
        config["feed"],
        encoding="utf-8",
        xml_declaration=True
    )

    return len(weapons), alerts


def main():
    for game_slug, config in GAMES.items():
        print(f"\n--- {config['name']} ---")

        data = fetch_data(game_slug)

        previous = load_previous(
            config["data"]
        )

        count, alerts = make_feed(
            game_slug,
            config,
            data,
            previous
        )

        save_data(
            data,
            config["data"]
        )

        print(f"Armes publiées : {count}")
        print(f"Changements détectés : {len(alerts)}")
        print(f"Flux généré : {config['feed']}")

        for alert in alerts:
            print(alert)

    print("\nTous les flux COD ont été générés avec succès.")


if __name__ == "__main__":
    main()
