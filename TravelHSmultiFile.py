import os
import pandas as pd
import numpy as np
from PIL import Image
from docx import Document
from docx.shared import Inches
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement

# Config - Change EXCEL_FILE, IMAGE_FOLDER, and OUTPUT_TEMPLATE paths 
EXCEL_FILE = "/Users/rmasters/Documents/Code/Python/TravelerHeadshots/TravelerHeadshots.xlsx"
IMAGE_FOLDER = "/Users/rmasters/Documents/Code/Python/TravelerHeadshots/TravelerHeadshots_cropped"
OUTPUT_TEMPLATE = "/Users/rmasters/Documents/Code/Python/TravelerHeadshots/wave_{wave}.docx"
MAX_TRAVELERS_PER_ROW = 4
MAX_TRAVELERS_PER_PAGE = 8
PHOTO_WIDTH_INCHES = 1.75

# Past trips columns (N–Z in Excel)
TRIP_COLUMNS = [
    "Cancun", "Costa Rica", "CTG", "Fiji", "Kona", "Maui 22",
    "Maui_1", "Panama", "Portugal", "Puerto Vallarta",
    "Spain", "Sydney", "Tahiti"
]

# Load Excel into DataFrame
df = pd.read_excel(EXCEL_FILE, dtype=str)
df = df.fillna("")

# Sorting
df["Branch"] = df["Branch"].astype(str).str.strip()
df["Branch_num"] = pd.to_numeric(df["Branch"], errors="coerce")
df["Wave_num"] = pd.to_numeric(df["Wave"], errors="coerce")
df["Branch_sort_key"] = df["Branch_num"].fillna(99999).astype(int)

df = df.reset_index(drop=True)
df = df.sort_values(
    by=["Wave_num", "Branch_sort_key", "Company"],
    ascending=[True, True, True],
    kind="quicksort"
)

# Debug check
print(df[["Branch", "Branch_num", "Branch_sort_key"]].drop_duplicates().to_string())

# Group by Wave (separate files)
for wave, wave_group in df.groupby("Wave"):
    doc = Document()

    section = doc.sections[-1]
    section.orientation = WD_ORIENT.LANDSCAPE
    new_width, new_height = section.page_height, section.page_width
    section.page_width = new_width
    section.page_height = new_height

    doc.add_heading(f"{wave}", level=0)

    first_company = True

    # Group by Branch → Company
    for (branch_sort_key, company), group in wave_group.groupby(["Branch_sort_key", "Company"]):
        if not first_company:
            doc.add_page_break()
        first_company = False

        # Add company heading
        heading_para = doc.add_heading(f"{company} (Branch {branch_sort_key})", level=1)
        hp_pr = heading_para._element.get_or_add_pPr()
        hp_keep = OxmlElement('w:keepNext')
        hp_pr.append(hp_keep)

        travelers = list(group.to_dict("records"))
        remaining_slots = MAX_TRAVELERS_PER_PAGE  # reset per company

        # Split into chunks of up to MAX_TRAVELERS_PER_ROW
        for i in range(0, len(travelers), MAX_TRAVELERS_PER_ROW):
            chunk = travelers[i:i + MAX_TRAVELERS_PER_ROW]

            # Page break if chunk won't fit
            if len(chunk) > remaining_slots:
                doc.add_page_break()
                remaining_slots = MAX_TRAVELERS_PER_PAGE

            # Create table with 6 rows
            table = doc.add_table(rows=6, cols=len(chunk) + 1)
            table.style = "Table Grid"

            fields = ["Wave", "Branch", "Company Name", "Legal Name", "Past Trips", "Photo"]
            for r, field in enumerate(fields):
                table.cell(r, 0).text = field

            for col, row in enumerate(chunk, start=1):
                table.cell(0, col).text = row.get("Wave", "")
                table.cell(1, col).text = row.get("Branch", "")
                table.cell(2, col).text = row.get("Company", "")
                table.cell(3, col).text = row.get("Legal Name", "")

                # Build Past Trips string
                trips = [trip for trip in TRIP_COLUMNS if str(row.get(trip, "")) == "1"]
                table.cell(4, col).text = ", ".join(trips) if trips else "—"

                # Image handling
                image_file = str(row.get("File Name", "")).strip()
                image_path = os.path.join(IMAGE_FOLDER, image_file)

                if os.path.exists(image_path) and image_file:
                    try:
                        with Image.open(image_path) as img:
                            if img.mode == 'RGBA':
                                img = img.convert('RGB')
                            if img.width > img.height:
                                img = img.rotate(-90, expand=True)
                            temp_path = os.path.join(IMAGE_FOLDER, "_temp_img.jpg")
                            img.save(temp_path, format='JPEG')

                        paragraph = table.cell(5, col).paragraphs[0]
                        run = paragraph.add_run()
                        run.add_picture(temp_path, width=Inches(PHOTO_WIDTH_INCHES))
                        paragraph.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

                        os.remove(temp_path)
                    except Exception as e:
                        table.cell(5, col).text = f"[Error: {e}]"
                else:
                    table.cell(5, col).text = "[Image not found]"

            # Prevent splitting rows across pages
            for row in table.rows:
                tr = row._element
                trPr = tr.get_or_add_trPr()
                cant_split = OxmlElement('w:cantSplit')
                trPr.append(cant_split)

            # Update remaining slots
            remaining_slots -= len(chunk)

    # Save one file per wave
    output_file = OUTPUT_TEMPLATE.format(wave=wave)
    doc.save(output_file)
    print(f"Saved {output_file}")
