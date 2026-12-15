SAMPLE DATA - fictional courses, rooms and instructors.

catalog.csv   course list (CSV, with a banner line)
sections.tsv  when and where each course meets (tab-separated, days written 4 ways)
rooms.json    rooms and buildings (JSON)
my_plan.csv   the courses one student wants to take

Hidden problems Nyame should find on its own:
- my plan: PHYS 351 and MATS 310 both meet MWF 10:00-10:50
- my plan: MATS 320 lab (Thu 2:00-4:50) overlaps MATH 341 (Tue/Thu 2:00-3:20)
- CS 210 and CS 211 overlap 11:30-11:50 MWF in the same room (COMP 100) with the same instructor
