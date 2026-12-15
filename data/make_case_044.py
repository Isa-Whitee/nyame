"""Builds fictional practice case MOCK-044 (Gull Harbor). Run: python3 make_case_044.py <output_folder>"""
import json, os, sys
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw

out = sys.argv[1]
case = os.path.join(out, "case_MOCK-044_lighthouse_cafe")
for sub in ("", "old", "media", "compare_these"):
    os.makedirs(os.path.join(case, sub), exist_ok=True)
BANNER = "[FICTIONAL PRACTICE DATA - NOT A REAL CASE]"


def write(name, text):
    with open(os.path.join(case, name), "w") as f:
        f.write(text)


def pdf(name, pages, banner=True):
    c = canvas.Canvas(os.path.join(case, name))
    for i, lines in enumerate(pages):
        y = 760
        if banner and i == 0 and lines:
            lines = [BANNER] + lines
        for line in lines:
            bold = line.startswith("#")
            c.setFont("Helvetica-Bold" if bold else "Helvetica", 12 if bold else 10.5)
            c.drawString(56, y, line.lstrip("#"))
            y -= 17
        c.showPage()
    c.save()


# ---------- Tables ----------
write("sightings_export_FINAL.csv", f"""{BANNER}
When,Where,Reported by,What happened,Wearing
4:00 PM,lighthouse cafe,staff schedule,shift start (tessa vale - head chef),
6:30 PM,lighthouse cafe,server (nina park),tessa plating on the line,black jacket
8:15 PM,anchor tavern,bartender (lou),rafe dunn orders a beer and stays,
2112,harbor fuel pump 3,gas station camera 2,woman buys gas with cash; grey sedan,green coat
21:12,harbor fuel pump 3,gas station camera 2,woman buys gas with cash; grey sedan,green coat
10:15 PM,lighthouse cafe,server (nina park),tessa back on the line,black jacket
nine-ish?,gull harbor pier,dog walker,someone running toward the cafe,
11:04 PM,lighthouse cafe,time clock,clock out (tessa vale),
""")

write("door_access_log.tsv", "Time\tLocation\tSource\tEvent\n"
      "8:58 PM\tlighthouse cafe back door\tkeycard reader\tcard 0117 (vale) exits\n"
      "9:30 PM\tlighthouse cafe office\tkeycard reader\tcard 0101 (marsh) enters office\n"
      "9:41 PM\tlighthouse cafe back door\tkeycard reader\tcard 0117 (vale) enters\n"
      "9:47 PM\tlighthouse cafe office\tkeycard reader\tcard 0117 (vale) enters office\n"
      "10:06 PM\tlighthouse cafe office\tkeycard reader\tcard 0117 (vale) exits office\n")

write("phone_records_owen.csv", "number,direction,datetime_utc,duration_sec,text_preview\n"
      "(555) 310-0117,outgoing text,2026-11-08 05:20,0,need to talk about your references. office. now.\n"
      "(555) 310-0117,incoming text,2026-11-08 05:22,0,on my way\n"
      "(555) 310-4410,incoming call,2026-11-08 02:05,94,\n")

tips = {"exported_by": "gull harbor tip line", "tips": [
    {"Tip ID": "GH-01", "Date received": "Nov 8", "Tipster": "anonymous",
     "Information": "a white van was parked behind the lighthouse cafe saturday night", "Credibility": "unverified"},
    {"Tip ID": "GH-02", "Date received": "11/8", "Tipster": "regular customer",
     "Information": "Owen and his old business partner Jules Moreno had a loud argument on friday",
     "Credibility": "medium"},
    {"Tip ID": "GH-03", "Date received": "Nov 9", "Tipster": "neighbor",
     "Information": "saw a woman in a green coat get out of a grey sedan by the back door around 9:40",
     "Credibility": "high"},
    {"Tip ID": "GH-04", "Date received": "Nov 9", "Tipster": "anonymous",
     "Information": "rafe dunn owed owen money for two months of fish deliveries", "Credibility": "low"},
]}
write("TIPS_export.json", json.dumps(tips, indent=2))

# ---------- Statements and notes ----------
pdf("statement_tessa_vale.pdf", [
    ["#Statement of Tessa Vale (fictional), head chef. Taken Sunday, November 8.",
     "",
     "I started my shift at 4 pm like always. Saturday was busy, a full dining room.",
     "I was on the line all night. I never left the kitchen, not even for a break.",
     "I had my black jacket on the whole time, I always do.",
     "I didn't see Owen after about 7. He said he had paperwork in the office."],
    ["I clocked out at 11 and drove straight home.",
     "I don't own a green coat. Lots of people drive grey cars.",
     "Owen and I got along fine. He trusted me with the kitchen.",
     "",
     "Signed, T. Vale"]])

write("statement - nina park (server).txt", f"""{BANNER}
Statement of Nina Park (fictional), server. Taken Sunday, November 8.

Tessa was cooking when I came in. I saw her plating around 6:30 in her black jacket.
Around 9 she wasn't on the line. Diego covered the grill for a while. I figured she was on a break.
She was back by 10:15, black jacket again, but her hair was wet. It was raining hard.
Owen went into the office after the dinner rush, maybe 9:30.
""")

write("interview notes (det. okafor).txt", f"""{BANNER}
Det. Okafor (fictional) - notes, Nov 8-9

- Victim: Owen Marsh, 52, owner of the Lighthouse Cafe. Found in the office by the baker at 6:40 am Sunday.
- Medical examiner's preliminary window: between 9 pm and 10:30 pm Saturday.
- Diego Ruiz (line cook): says Tessa asked him to cover the grill "around 8:55" and left out the back.
  Says she came back "after 9:40" through the back door, wearing a green coat over her chef whites.
- Staff parking list: Tessa Vale drives a grey sedan. Rafe Dunn drives a white van (deliveries).
- Rafe Dunn: at the Anchor Tavern from about 8 until close. Bartender confirms. Owed Owen money.
- Jules Moreno: former partner, argued with Owen Friday. Says she was at her sister's in Newport all Saturday.
- Owen's laptop: an open browser tab, "Saltwater Grill - staff verification". He was checking references.
- Office safe untouched. Cash drawer untouched. Not a robbery.
""")

write("statement_diego.txt", f"""{BANNER}
Statement of Diego Ruiz (fictional), line cook.

Tessa asked me to take the grill like 8:55. She went out the back door.
She came back after 9:40 in a green coat, soaking wet, and went straight to the office.
Ten minutes later she was back on the line in her black jacket like nothing happened.
""")

# ---------- Things Nyame should report, not crash on ----------
write("empty_notes.txt", "")
write("old/statement_tessa_vale_DRAFT.txt", f"""{BANNER}
DRAFT - not signed
I started at 4 pm. Didn't leave the kitchen. Black jacket all night.
""")
write("old/door_access_log_backup.tsv", "Time\tLocation\tSource\tEvent\n"
      "8:58 PM\tlighthouse cafe back door\tkeycard reader\tcard 0117 (vale) exits\n")
pdf("medical_examiner_scan.pdf", [[]], banner=False)  # a scan: a page with no text in it
with open(os.path.join(case, "cam2_export.dat"), "wb") as f:
    f.write(bytes(range(256)) * 8)  # a video system export Nyame can't read
for name, label in (("cam2_harbor_fuel_2112.png", "CAM 2  HARBOR FUEL  21:12"),
                    ("cam1_back_door_2141.png", "CAM 1  BACK DOOR  21:41")):
    img = Image.new("RGB", (480, 270), (38, 41, 46))
    d = ImageDraw.Draw(img)
    d.rectangle([150, 90, 230, 230], fill=(46, 125, 70))  # a figure in a green coat
    d.ellipse([170, 55, 210, 95], fill=(120, 110, 100))
    d.text((12, 10), label + "   (FICTIONAL)", fill=(220, 220, 220))
    img.save(os.path.join(case, "media", name))

# ---------- For the Compare documents page ----------
pdf("compare_these/tessa_vale_job_application.pdf", [[
    "#Tessa Vale",
    "tessa.vale@example.com | (555) 310-0117",
    "#Experience",
    "Saltwater Grill Inc          Mar 2019 - Jan 2024",
    "Head Chef",
    "Ran a 12-person kitchen and cut food costs by $40,000 a year.",
    "Bayview Hotel                Jun 2016 - Feb 2019",
    "Sous Chef",
    "#Education",
    "Coastal Culinary Institute   2014 - 2016",
]])
pdf("compare_these/saltwater_grill_reference_check.pdf", [[
    "#Saltwater Grill - staff verification",
    "Requested by: Owen Marsh, Lighthouse Cafe",
    "Employee: Tessa Vale",
    "Contact on file: tessa.vale@example.com",
    "Saltwater Grill",
    "Line Cook",
    "Aug 2021 - Jan 2024",
    "Notes: not eligible for rehire.",
]])

write("READ_ME_FIRST.txt", f"""{BANNER}
CASE MOCK-044: THE LIGHTHOUSE CAFE (Gull Harbor)
Everything in this folder is made up. The people, the town and the events are fictional.

Owen Marsh, owner of the Lighthouse Cafe, was found dead in the cafe office on Sunday morning.
Your job: use Nyame to work out what happened Saturday night.

HOW TO TEST
1. Open https://nyame-data.streamlit.app
2. Case analysis page: upload EVERY file in this folder (including the old/ and media/ files),
   except the compare_these/ folder. Click "Analyze these files".
3. Look at the Overview, Link graph, Timeline, Flags and Files & problems tabs.
   Which sightings contradict each other? What does Nyame say it couldn't read?
4. Compare documents page: upload the 2 files in compare_these/. Do they add up?
5. Decide who you think did it and why. Then open the answer key.

Things to notice: messy times (2112, 21:12, nine-ish?), a duplicate row, an empty file,
a scanned PDF, a file Nyame can't read, and a red herring or two.
""")

with open(os.path.join(out, "ANSWER_KEY_open_after.txt"), "w") as f:
    f.write(f"""{BANNER}
ANSWER KEY - MOCK-044 (don't upload this)

WHO: Tessa Vale, the head chef (fictional).
WHY: Owen was checking her references. The Compare documents page shows her application says
     "Head Chef, Mar 2019 - Jan 2024" at Saltwater Grill, but the reference check says
     "Line Cook, Aug 2021 - Jan 2024" and not eligible for rehire. She lied to get the job, and Owen
     texted her at 9:20 PM (05:20 UTC): "need to talk about your references. office. now."

WHAT NYAME SHOULD SURFACE
- Place conflict: the schedule and time clock put Tessa at the cafe 4:00 PM - 11:04 PM, but camera 2
  shows a woman in a green coat at Harbor Fuel at 9:12 PM in a grey sedan (Tessa drives a grey sedan).
- Clothing flip: black jacket (6:30) -> green coat (9:12) -> black jacket (10:15). She says she
  never changed and doesn't own a green coat.
- Door log: her card exits the back door 8:58, re-enters 9:41, goes into the office 9:47 - 10:06,
  right after Owen enters the office at 9:30. Inside the 9:00 - 10:30 window.
- Her own statement (PDF) says she never left the kitchen. Nina, Diego and tip GH-03 all disagree.
- Compare documents: different job title and different dates at Saltwater Grill.

RED HERRINGS
- Rafe Dunn and the white van: owed money, but the bartender places him at the Anchor Tavern all night.
- Jules Moreno: argued Friday, but was in Newport Saturday.

DATA PROBLEMS NYAME SHOULD REPORT
- duplicate camera row (2112 and 21:12 are the same sighting), "nine-ish?" can't be read as a time,
  empty_notes.txt is empty, medical_examiner_scan.pdf has no text (scan, needs OCR),
  cam2_export.dat can't be read, phone_records_owen.csv is a table Nyame doesn't know yet
  (and its times are UTC, 8 hours ahead), old/ has a draft and a backup copy.
- Some "time disagreement" flags are noise: that rule assumes one subject, and this case has several people.
""")
print("built", case)
