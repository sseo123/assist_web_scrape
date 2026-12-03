from urllib.parse import urlparse
from scraper import ReviewNeeded, complete_plans, read_agreement


def show_group(
    title,
    group_requirements,
    courses,
    ask=input,
    skip_unarticulated=False
):
    active = []

    for requirement in group_requirements:
        if not requirement["options"]:
            if skip_unarticulated:
                print(
                    "\nNO CC PATH (skipped):",
                    requirement["label"]
                )
                continue

            print(
                "\nNO COMPLETE CC PATH:",
                requirement["label"]
            )
            return None

        active.append(requirement)

    if not active:
        return []

    plans = complete_plans(active)

    # A course is unavoidable if it appears
    # in every valid complete plan.
    mandatory = set.intersection(
        *(set(plan) for plan in plans)
    )

    print(f"\n{title}")

    if not mandatory:
        print(
            "No individual course appears "
            "in every valid plan."
        )

    for i, code in enumerate(sorted(mandatory), 1):
        print(f"{i}. {code} — {courses[code]}")

    choices = [
        requirement
        for requirement in active
        if len(requirement["options"]) > 1
    ]

    if choices:
        print("\nYOUR CHOICES")

    for requirement in choices:
        print("\n" + requirement["label"])
        print(
            "Instruction:",
            requirement["instruction"]
        )

        for i, option in enumerate(
            requirement["options"],
            1
        ):
            print(
                f"  {i}. "
                + " AND ".join(sorted(option))
            )

            matching = [
                row["university_course"]
                for row in requirement["rows"]
                if option in row["options"]
            ]

            for university_course in matching:
                print(
                    "     University requirement:",
                    university_course
                )

        while True:
            answer = ask(
                "Choose an option number, "
                "or Enter for automatic: "
            ).strip()

            if not answer:
                break

            if (
                answer.isdigit()
                and 1 <= int(answer)
                <= len(requirement["options"])
            ):
                selected = requirement["options"][
                    int(answer) - 1
                ]

                requirement["options"] = [selected]
                break

            print(
                "Please enter one of the "
                "listed option numbers."
            )

    return active


def show_results(
    courses,
    requirements,
    reviews,
    strongly_recommended,
    ask=input
):
    print(
        "\nSCOPE: recognized required course groups "
        "in this agreement."
    )
    print(
        "Admission prose, prerequisites, grades, "
        "and deadlines still need checking."
    )

    if reviews:
        print("\nNEEDS REVIEW:")

        for issue in reviews:
            print("-", issue)

        if not requirements and not strongly_recommended:
            return

    combined = []

    if requirements:
        active_required = show_group(
            "COURSES YOU MUST TAKE "
            "(within these modeled requirements)",
            requirements,
            courses,
            ask=ask
        )
        if active_required is None:
            return
        combined.extend(active_required)

    if strongly_recommended:
        active_recommended = show_group(
            "STRONGLY RECOMMENDED COURSES",
            strongly_recommended,
            courses,
            ask=ask,
            skip_unarticulated=True
        )
        if active_recommended:
            combined.extend(active_recommended)

    if not combined:
        return

    # Recalculate once at the end after applying all choices.
    plans = complete_plans(combined)

    minimum = min(len(plan) for plan in plans)

    shortest = [
        plan
        for plan in plans
        if len(plan) == minimum
    ]

    chosen = shortest[0]

    print(
        "\nSUGGESTED PLAN — respecting your choices"
    )

    for i, code in enumerate(sorted(chosen), 1):
        print(f"{i}. {code} — {courses[code]}")

    print(
        f"\n{minimum} unique courses "
        "for the modeled requirements."
    )

    if len(shortest) > 1:
        print(
            f"There are {len(shortest)} equally short "
            "course sets; this is one."
        )


# --------------------------------------------------
# Open one ASSIST agreement.
# --------------------------------------------------

def main():
    from playwright.sync_api import sync_playwright

    url = input(
        "Paste one full ASSIST major agreement URL: "
    ).strip()

    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in {
            "assist.org",
            "www.assist.org"
        }
    ):
        print(
            "Use a URL starting directly "
            "with https://assist.org/"
        )
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        try:
            page = browser.new_page()

            page.goto(
                url,
                wait_until="domcontentloaded"
            )

            page.locator(
                ".groupContainer > .group"
            ).first.wait_for(timeout=30000)

            print(
                "\n"
                + page.locator(
                    ".instReceiving"
                ).inner_text()
            )

            print(
                page.locator(
                    ".resultsBoxHeader h1"
                ).inner_text()
            )

            result = read_agreement(page.content())

            courses, requirements, reviews, strongly_recommended = result

            show_results(
                courses,
                requirements,
                reviews,
                strongly_recommended
            )

            input(
                "\nPress Enter to close the browser."
            )

        except ReviewNeeded as error:
            print("\nNEEDS REVIEW:", error)

        finally:
            browser.close()


if __name__ == "__main__":
    main()
