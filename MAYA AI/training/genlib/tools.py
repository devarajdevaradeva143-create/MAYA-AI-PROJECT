"""Tool-call samples for apps, websites, reminders, and system control."""

from __future__ import annotations

from genlib.common import (
    APPS,
    REMINDER_TITLES,
    SEARCH_QUERIES,
    TIME_COMBOS,
    WEBSITES,
    tool_sample,
)

APP_PROMPTS = [
    "{app} open pannu da.",
    "{app}-a open pannu.",
    "Please {app} open pannu.",
    "Enakku {app} venum, open pannu.",
    "{app} launch pannu.",
    "{app}-a launch pannu da.",
]

SITE_PROMPTS = [
    "{site} open pannu da.",
    "{site}-la po.",
    "{site} website open pannu.",
    "{url} open pannu.",
    "Browser-la {site} open pannu.",
    "{site}-a browser-la open pannu da.",
]

SEARCH_PROMPTS = [
    '"{query}" search pannu da.',
    'Google-la "{query}" search pannu.',
    '"{query}" pathi search pannu.',
    'Enakku "{query}" pathi theriyanum, search pannu.',
    '"{query}" web search pannu.',
    '"{query}"-a search pannu da.',
]


def tool_calling_samples(limit: int):
    count = 0
    for app in APPS[:60]:
        for prompt in APP_PROMPTS:
            yield tool_sample(prompt.format(app=app), "open_app", {"app_name": app})
            count += 1
            if count >= limit:
                return
    for site, url in WEBSITES[:60]:
        for prompt in SITE_PROMPTS:
            yield tool_sample(
                prompt.format(site=site, url=url),
                "open_website",
                {"url": url},
            )
            count += 1
            if count >= limit:
                return


def automation_samples(limit: int):
    count = 0
    for title in REMINDER_TITLES[:40]:
        for combo in TIME_COMBOS:
            repeat = combo["repeat"]
            time = combo["time"]
            if repeat == "daily":
                prompt = f"Daily {time} {title} reminder set pannu."
            elif repeat == "weekly":
                prompt = f"Every {combo['day']} {time} {title} reminder set pannu."
            elif repeat == "monthly":
                prompt = f"Every month {combo['day']} {time} {title} reminder set pannu."
            else:
                prompt = f"Tomorrow {time} {title} reminder set pannu."
            yield tool_sample(
                prompt,
                "create_reminder",
                {"title": title, "time": time, "repeat": repeat},
            )
            count += 1
            if count >= limit:
                return


def website_samples(limit: int):
    count = 0
    for site, url in WEBSITES[60:120]:
        for prompt in SITE_PROMPTS:
            yield tool_sample(
                prompt.format(site=site, url=url),
                "open_website",
                {"url": url},
            )
            count += 1
            if count >= limit:
                return
    for query in SEARCH_QUERIES[:60]:
        for prompt in SEARCH_PROMPTS:
            yield tool_sample(
                prompt.format(query=query),
                "web_search",
                {"query": query},
            )
            count += 1
            if count >= limit:
                return


VOLUME_PROMPTS = [
    "Volume {level}% ku set pannu.",
    "Sound-a {level} ku set pannu.",
    "Volume {level} percent-a maathu.",
    "Speaker volume {level}% pannu.",
    "Volume-a {level} ku kondu va.",
    "Volume-a {level}% la vechuko da.",
]

VOLUME_LEVELS = list(range(0, 101))


def os_control_samples(limit: int):
    count = 0
    for app in APPS[60:120]:
        for prompt in APP_PROMPTS:
            yield tool_sample(prompt.format(app=app), "open_app", {"app_name": app})
            count += 1
            if count >= limit:
                return
    for level in VOLUME_LEVELS:
        for prompt in VOLUME_PROMPTS:
            yield tool_sample(
                prompt.format(level=level),
                "set_volume",
                {"level": level},
            )
            count += 1
            if count >= limit:
                return
