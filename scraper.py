import re
from itertools import product
from dom import Document, Element, text_at


class ReviewNeeded(ValueError):
    pass
# --------------------------------------------------
# Represent each valid option as a set of course codes.
#
# A OR B:
#     {"A"}, {"B"}
#
# A AND B:
#     {"A", "B"}
#
# Sets automatically remove duplicate course codes.
# --------------------------------------------------

def unique_options(options):
    return sorted(
        set(options),
        key=lambda option: (len(option), sorted(option))
    )


def combine(left, right):
    """Combine requirements that must BOTH be satisfied."""

    if len(left) * len(right) > 50000:
        raise ReviewNeeded(
            "Too many combinations for this first planner."
        )

    options = unique_options(
        a | b
        for a, b in product(left, right)
    )

    if len(options) > 5000:
        raise ReviewNeeded(
            "More than 5,000 combinations; narrow the selection."
        )

    return options


def read_courses(sending, courses):
    """Read one sending-side expression, preserving brackets."""

    tokens = []

    def visit(node):
        if node.has("courseLine"):
            code = text_at(node, "prefixCourseNumber")

            if not code:
                raise ReviewNeeded(
                    "A course has no recognized course code."
                )

            courses[code] = text_at(node, "courseTitle")

            tokens.append([frozenset([code])])

        elif node.tag == "awc-view-conjunction":
            operator = node.text.upper()

            if operator not in {"AND", "OR"}:
                raise ReviewNeeded(
                    f"Unknown conjunction: {operator}"
                )

            tokens.append(operator)

        elif node.has("bracketWrapper"):
            content = node.find("bracketContent")

            if content is None:
                raise ReviewNeeded(
                    "A bracket group has no recognized contents."
                )

            tokens.append(read_courses(content, courses))

        elif node.has("attribute"):
            # Every course in this one agreement belongs
            # to the selected community college.
            allowed_attributes = (
                r"(?:Complete entire sequence at same institution"
                r"(?: prior to transfer)?"
                r"|Must complete an additional university course "
                r"after transfer to satisfy this requirement)\.?"
            )

            if not re.fullmatch(
                allowed_attributes,
                node.text,
                re.I
            ):
                raise ReviewNeeded(
                    f"Review course condition: {node.text}"
                )

        elif node.tag not in {
            "script", "style", "svg", "app-icon"
        }:
            for child in node.children:
                if isinstance(child, Element):
                    visit(child)

                elif child.strip():
                    raise ReviewNeeded(
                        "Review sending-side text: "
                        + child.strip()
                    )

    for child in sending.children:
        if isinstance(child, Element):
            visit(child)

        elif child.strip():
            raise ReviewNeeded(
                "Review sending-side text: "
                + child.strip()
            )

    if not tokens:
        raise ReviewNeeded(
            f"No recognized course structure: {sending.text}"
        )

    # Expected order:
    # course, operator, course, operator, course...
    if len(tokens) % 2 == 0:
        raise ReviewNeeded(
            "Unrecognized course/conjunction order."
        )

    for i, token in enumerate(tokens):
        should_be_operator = bool(i % 2)

        if isinstance(token, str) != should_be_operator:
            raise ReviewNeeded(
                "Unrecognized course/conjunction order."
            )

    operators = set(tokens[1::2])

    if len(operators) > 1:
        raise ReviewNeeded(
            "Mixed AND/OR without recognized brackets."
        )

    if operators == {"OR"}:
        return unique_options(
            option
            for branch in tokens[::2]
            for option in branch
        )

    options = [frozenset()]

    for branch in tokens[::2]:
        options = combine(options, branch)

    return options


# --------------------------------------------------
# Read mapping rows, groups, and section instructions.
# --------------------------------------------------

def parse_rows(section, courses):
    rows = []

    for row in section.find_all("articRow"):
        sending = row.find("rowSending")
        receiving = row.find("rowReceiving")

        if sending is None or receiving is None:
            raise ReviewNeeded(
                "A mapping is missing its university or CC side."
            )

        unavailable = {
            "No Course Articulated",
            "This course must be taken at the university after transfer"
        }

        if sending.text in unavailable:
            # An unavailable mapping is not a free,
            # zero-course way to complete a requirement.
            options = []
        else:
            options = read_courses(sending, courses)

        rows.append({
            "university_course": receiving.text,
            "options": options
        })

    if not rows:
        raise ReviewNeeded(
            "No mapping rows found in a section."
        )

    return rows


def read_agreement(html):
    root = Document(html).root

    courses = {}
    requirements = []
    need_review = []
    strongly_recommended = []

    area = "Unclassified"

    for element in root.walk():
        if element.has("areaTitle"):
            area = element.text

        if not element.has("group"):
            continue

        number = text_at(element, "groupNumber") or "?"
        header = element.find("instructionsHeader")

        instruction = header.text if header else ""

        instruction = re.sub(
            r"\s*([,.])\s*",
            r"\1 ",
            instruction
        ).strip()

        label = f"Group {number} ({area})"

        # Keep recommendations separate from requirements.
        if "RECOMMEND" in area.upper():
            target = strongly_recommended
        elif "REQUIRED" in area.upper():
            target = requirements
        else:
            need_review.append(
                f"{label}: check whether this group is required."
            )
            continue

        try:
            choose_one = re.fullmatch(
                r"Complete 1 course from ([A-Z])\.?",
                instruction,
                re.I
            )

            all_sections = re.fullmatch(
                r"Complete [A-Z]"
                r"(?:,\s*[A-Z])*"
                r"(?:,?\s+and\s+[A-Z])?\.?",
                instruction
            )

            if choose_one:
                references = {
                    choose_one.group(1).upper()
                }

            elif all_sections:
                references = set(
                    re.findall(r"\b[A-Z]\b", instruction)
                )

            elif (
                instruction.lower().rstrip(".")
                == "complete the following"
            ):
                references = None

            else:
                raise ReviewNeeded(
                    f"Unknown group instruction: {instruction}"
                )

            sections = element.find_all("articSectionMain")

            if not sections:
                raise ReviewNeeded(
                    "No recognized sections in this group."
                )

            seen = set()

            for section in sections:
                letter = text_at(section, "sectionLeft")

                if (
                    references is not None
                    and letter not in references
                ):
                    continue

                seen.add(letter)

                # The section instruction sits outside
                # articSectionMain, inside this wrapper.
                wrapper = section.parent

                while (
                    wrapper is not None
                    and not wrapper.has("emphasis--section")
                    and wrapper is not element
                ):
                    wrapper = wrapper.parent

                if wrapper is not element:
                    local_instruction = text_at(
                        wrapper,
                        "sectionAdvisements"
                    )
                else:
                    local_instruction = ""

                local_rule = (
                    local_instruction.lower().rstrip(".")
                )

                if (
                    local_rule
                    == "complete 1 course from the following"
                ):
                    mode = "one"

                elif local_rule in {
                    "",
                    "complete the following"
                }:
                    mode = "one" if choose_one else "all"

                else:
                    raise ReviewNeeded(
                        "Unknown section instruction: "
                        + local_instruction
                    )

                rows = parse_rows(section, courses)

                section_name = (
                    f"Group {number}, "
                    f"section {letter or '(unlabeled)'}"
                )

                if mode == "one":
                    # Choose one complete mapping from
                    # this section, keeping its ANDs intact.
                    options = unique_options(
                        option
                        for row in rows
                        for option in row["options"]
                    )

                    target.append({
                        "label": (
                            section_name
                            + ": choose one complete option"
                        ),
                        "options": options,
                        "rows": rows,
                        "instruction": (
                            local_instruction or instruction
                        )
                    })

                else:
                    # Every row in this section is required.
                    # Each row may still contain OR choices.
                    for row in rows:
                        target.append({
                            "label": (
                                section_name
                                + ": "
                                + row["university_course"]
                            ),
                            "options": row["options"],
                            "rows": [row],
                            "instruction": (
                                local_instruction or instruction
                            )
                        })

            if (
                references is not None
                and not references <= seen
            ):
                raise ReviewNeeded(
                    "A referenced section was not found."
                )

        except ReviewNeeded as error:
            need_review.append(f"{label}: {error}")

    if not requirements and not need_review:
        need_review.append(
            "No recognized required course groups were found."
        )

    return courses, requirements, need_review, strongly_recommended    


# --------------------------------------------------
# Compare complete plans and print the results.
# --------------------------------------------------

def complete_plans(requirements):
    plans = [frozenset()]

    for requirement in requirements:
        plans = combine(
            plans,
            requirement["options"]
        )

    return plans

