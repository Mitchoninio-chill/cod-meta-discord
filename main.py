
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
        "title": "🔫 Warzone - Top 10"
    },
    "modernwarfare4": {
        "name": "Modern Warfare 4",
        "feed": "feed-mw4.xml",
        "data": "data/modernwarfare4.json",
        "title": "🔫 Modern Warfare 4 - Top 10"
    },
    "blackops7": {
        "name": "Black Ops 7",
        "feed": "feed-bo7.xml",
        "data": "data/blackops7.json",
        "title": "🔫 Black Ops 7 - Top 10"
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
        raise ValueError(f"Données invalides pour {game_slug}")

    return data


def load_previous(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)

    return None


def save_data(data, path):
    os.makedirs("data", exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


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
            alerts.append(f"🆕 {name} entre dans le Top 10")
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
            message = f"🔄 Configuration modifiée : {name}"

        alerts.append(message)

    for key, weapon in old_weapons.items():
        if key not in new_weapons:
            alerts.append(
                f"❌ {weapon.get('name', 'Arme')} sort du Top 10"
            )

    return alerts


def create_description(game_name, weapons, alerts, page_url):
    updated_at = datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC")

    lines = [
        f"<b>🎯 MÉTA {game_name.upper()} — TOP 10 DES ARMES</b>",
        f"<b>Dernière mise à jour :</b> {updated_at}",
        "<b>Source des données :</b> MetaRadar",
        "",
    ]

    if alerts:
        lines.extend([
            "<b>🚨 CE QUI A CHANGÉ DANS LA MÉTA</b>",
            *alerts,
            "",
        ])
    else:
        lines.extend([
            "<b>ℹ️ Aucun changement détecté dans le Top 10 depuis la dernière vérification.</b>",
            "",
        ])

    if not weapons:
        lines.append("Aucune arme classée dans le Top 10 n'a été fournie par la source.")

    for weapon in weapons:
        rank = weapon.get("rank", "?")
        name = weapon.get("name", "Arme")
        tier = weapon.get("tier") or weapon.get("tierLetter") or "Non précisé"
        attachments = get_attachments(weapon)

        build = weapon.get("build") or {}
        code = build.get("shareCode") or "Non disponible"
        url = weapon.get("url") or page_url

        lines.extend([
            f'<b>#{rank} — <a href="{url}">{name}</a></b>',
            f"<b>Niveau :</b> {tier}",
            f"<b>Accessoires :</b> {', '.join(attachments) or 'Non disponibles'}",
            f"<b>Code de configuration :</b> {code}",
            "",
        ])

    lines.extend([
        "<i>Les noms des armes et accessoires sont conservés dans leur appellation officielle en jeu.</i>",
        f'<a href="{page_url}">Voir la méta complète sur MetaRadar</a>',
    ])

    return "<br/>".join(lines)



def create_compact_description(game_name, weapons, alerts, page_url):
    updated_at = datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC")
    class_names = {
        "AR": "Fusil d'assaut",
        "SMG": "Mitraillette",
        "SR": "Fusil de précision",
        "LMG": "Mitrailleuse",
        "MR": "Fusil tactique",
        "SG": "Fusil à pompe",
        "Pistols": "Pistolet",
    }

    lines = [
        f"<b>🎯 TOP 10 DES ARMES MÉTA — {game_name.upper()}</b>",
        f"🗓️ Mise à jour : {updated_at}",
        "📋 Classement et configurations directement dans Discord",
        "",
        "━━━━━━━━━━━━━━━━━━",
        "",
    ]

    if alerts:
        lines.extend([
            "<b>🚨 CHANGEMENTS DE LA MÉTA</b>",
            *alerts,
            "",
            "━━━━━━━━━━━━━━━━━━",
            "",
        ])

    if not weapons:
        lines.append("Aucune arme classée dans le Top 10 n'a été fournie par la source.")

    medals = {1: "🥇", 2: "🥈", 3: "🥉"}

    for weapon in weapons:
        rank = rank_value(weapon)
        name = weapon.get("name", "Arme")
        tier = weapon.get("tier") or weapon.get("tierLetter") or "Non précisé"
        category = class_names.get(weapon.get("class"), weapon.get("class") or "Non précisée")
        role = weapon.get("role") or "Non précisé"
        build = weapon.get("build") or {}
        attachments = build.get("attachments") or []
        code = build.get("shareCode")
        prefix = medals.get(rank, f"#{rank}")

        lines.extend([
            f"<b>{prefix} {name}</b>",
            f"🏷️ Type : {category}",
            f"⭐ Niveau : {tier}",
            f"🎮 Utilisation : {role}",
            "",
            "<b>🧩 ACCESSOIRES À ÉQUIPER</b>",
        ])

        if attachments:
            for attachment in attachments:
                if isinstance(attachment, dict):
                    slot = attachment.get("slot") or "Accessoire"
                    attachment_name = attachment.get("name") or attachment.get("label") or "Non précisé"
                    lines.append(f"• {slot} : {attachment_name}")
                else:
                    lines.append(f"• {attachment}")
        else:
            lines.append("• Configuration non disponible")

        lines.extend([
            "",
            f"🔢 Code de configuration : <code>{code}</code>" if code else "🔢 Code de configuration : non fourni par MetaRadar",
            "",
            "━━━━━━━━━━━━━━━━━━",
            "",
        ])

    lines.append(f'<a href="{page_url}">🔗 Source et détails complémentaires : MetaRadar</a>')
    return "<br/>".join(lines)

def make_feed(game_slug, config, data, previous):
    weapons = get_top_weapons(data)
    alerts = detect_changes(weapons, previous)

    game_info = data.get("game") or {}
    page_url = game_info.get("url") or "https://metaradar.gg/"

    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    # Titre général identique pour éviter les répétitions MEE6.
    ET.SubElement(channel, "title").text = "COD Meta"
    ET.SubElement(channel, "link").text = page_url
    ET.SubElement(channel, "description").text = (
        f"Classement des armes et configurations - {config['name']}. "
        "Data by MetaRadar."
    )

    current_state = [
        {
            "slug": weapon_id(weapon),
            "signature": signature(weapon)
        }
        for weapon in weapons
    ]
    content = json.dumps(current_state, ensure_ascii=False, sort_keys=True)
    previous_state = [
        {
            "slug": weapon_id(weapon),
            "signature": signature(weapon)
        }
        for weapon in get_top_weapons(previous)
    ] if previous else []
    previous_content = json.dumps(
        previous_state, ensure_ascii=False, sort_keys=True
    )

    # Un GUID par transition de méta : stable entre deux vérifications,
    # différent si la méta change, même si elle revient à un ancien classement.
    guid_version = "mee6-mw4-format-v11" if game_slug == "modernwarfare4" else ("mee6-compact-v4" if game_slug == "warzone" else "mee6-compact-v3")
    guid_source = guid_version + "|" + previous_content + "|" + content
    guid = hashlib.sha256(guid_source.encode("utf-8")).hexdigest()

    if game_slug in ("warzone", "modernwarfare4"):
        title = (
            f"🚨 {config['name']} — MÉTA MODIFIÉE"
            if alerts else f"🎯 {config['name']} — TOP 10 DE LA MÉTA"
        )
        description = create_compact_description(
            config["name"], weapons, alerts, page_url
        )
    else:
        title = (
            f"🚨 {config['name']} - META MODIFIÉE"
            if alerts else config["title"]
        )
        description = create_description(
            config["name"], weapons, alerts, page_url
        )

    # Conserver les anciennes entrées RSS : MEE6 peut ainsi récupérer
    # les changements même s'ils arrivent entre deux lectures du flux.
    existing_items = []
    if os.path.exists(config["feed"]):
        try:
            old_tree = ET.parse(config["feed"])
            old_channel = old_tree.getroot().find("channel")
            if old_channel is not None:
                existing_items = old_channel.findall("item")
        except (ET.ParseError, OSError):
            existing_items = []

    known_guids = {
        node.text for old_item in existing_items
        if (node := old_item.find("guid")) is not None and node.text
    }

    if guid not in known_guids:
        if game_slug == "modernwarfare4":
            # Deux messages pour rester sous la limite d'un embed Discord.
            publication_parts = [
                (weapons[:5], "PARTIE 1/2", alerts),
                (weapons[5:10], "PARTIE 2/2", []),
            ]
        else:
            publication_parts = [(weapons, None, alerts)]

        for part_index, (part_weapons, part_label, part_alerts) in enumerate(publication_parts, start=1):
            item = ET.SubElement(channel, "item")
            item_title = title if part_label is None else f"{title} — {part_label}"
            item_description = description if part_label is None else create_compact_description(
                f"{config['name']} • {part_label}",
                part_weapons,
                part_alerts,
                page_url
            )
            ET.SubElement(item, "title").text = item_title
            ET.SubElement(item, "description").text = item_description
            ET.SubElement(item, "link").text = page_url
            item_guid = guid if part_label is None else f"{guid}-part-{part_index}"
            ET.SubElement(item, "guid", isPermaLink="false").text = item_guid
            ET.SubElement(item, "pubDate").text = format_datetime(
                datetime.now(timezone.utc)
            )

        for old_item in existing_items:
            channel.append(old_item)

        # Limiter la taille du flux tout en gardant un historique suffisant.
        items = channel.findall("item")
        for old_item in items[30:]:
            channel.remove(old_item)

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
        previous = load_previous(config["data"])

        count, alerts = make_feed(
            game_slug,
            config,
            data,
            previous
        )

        save_data(data, config["data"])

        print(f"Armes publiées : {count}")
        print(f"Changements détectés : {len(alerts)}")
        print(f"Flux généré : {config['feed']}")

        for alert in alerts:
            print(alert)

    print("\nTous les flux COD ont été générés.")


if __name__ == "__main__":
    main()
