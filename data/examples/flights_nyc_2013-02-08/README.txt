REAL DATA: New York City departures, February 8, 2013 (the day the Nemo blizzard hit).

Source: U.S. Bureau of Transportation Statistics (flights), FAA (planes, airports), NOAA via
Iowa Environmental Mesonet (weather), packaged as the open nycflights13 dataset (data is public domain, CC0).

flights_2013-02-08.csv   every departure from JFK, LGA and EWR that day
airlines.json            carrier code -> airline name
airports.tsv             airport codes (faa) -> name, location (tab-separated)
planes.csv               tail number -> manufacturer, model, year
weather_2013-02-08.csv   hourly weather at the three airports

Why it's annoying: times are numbers like 517 (5:17) or 2359; cancelled flights have blanks;
some tail numbers are missing or not in planes.csv; airports are joined by a column called
'faa' in one file and 'origin' / 'dest' in another; weather joins on airport AND hour.
