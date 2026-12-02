from urllib.parse import urlparse
from scraper import ReviewNeeded, complete_plans, read_agreement


def show_results(
    courses,
    requirements,
    reviews,
    skipped,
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
        print(
            "\nNEEDS REVIEW — "
            "no complete suggested plan was produced:"
        )

        for issue in reviews:
            print("-", issue)

        return

    for requirement in requirements:
        if not requirement["options"]:
            print(
                "\nNO COMPLETE CC PATH:",
                requirement["label"]
            )
            return

    plans = complete_plans(requirements)

    # A course is unavoidable if it appears
    # in every valid complete plan.
    mandatory = set.intersection(
        *(set(plan) for plan in plans)
    )

    print(
        "\nCOURSES YOU MUST TAKE "
        "(within these modeled requirements)"
    )

    if not mandatory:
        print(
            "No individual course appears "
            "in every valid plan."
        )

    for i, code in enumerate(sorted(mandatory), 1):
        print(f"{i}. {code} — {courses[code]}")


    # add here, courses in strongly recomended

    if skipped:
        print("\nSTRONGLY RECOMMENDED COURSES")
     
    for i, code in enumerate(skipped):
        print(f"{i}. {code} — {courses[code]}")


    print("\nYOUR CHOICES")


    for requirement in requirements:
        if len(requirement["options"]) <= 1:
            continue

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

    # Recalculate after applying the student's choices.
    plans = complete_plans(requirements)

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

            courses, requirements, reviews, skipped = result

            show_results(
                courses,
                requirements,
                reviews,
                skipped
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
