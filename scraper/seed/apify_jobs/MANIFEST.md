# Apify job seed (MANIFEST)

Collected 2026-09-29 for CourseDigi's 10 new cities (owner decision 2026-09-29, see ../../DATA_NOTES.md) with
Apify actors run through the Apify MCP tools on the owner's free-tier account:

| board | actor | price (free tier) |
|---|---|---|
| Indeed India | `valig/indeed-jobs-scraper` | $0.0001 / job + $0.001 / start |
| Naukri | `valig/naukri-jobs-scraper` (search mode only; no detail / contact modes) | $0.0004 / job + $0.001 / start |
| National Career Service | `jobsapi/ncs-jobs-search-scraper` | $0.00299 / job + $0.001 / start |

Format of every `*.json`: `coursedigi.apify_jobs.v1`, one file per actor run (see ../../README.md,
"Apify job seed"). Import with `coursedigi-scraper import-apify-seed`.

## How the files were made

* Runs were started with `waitSecs: 0`, `memory: 256`, a `maxTotalChargeUsd` cap per run, and read back with
  `get-dataset-items` asking only for the fields below. Several priority roles were batched into one run
  (Indeed: `title:(a or "b c" ...)`, restricted to job titles from Ahmedabad on; Pune used a plain OR query,
  which also matches descriptions and returned more off-role ads. Naukri: comma-separated keywords,
  `experience: 0`, `jobAge: 30`, newest first). NCS: one or two broad queries per city.
* Kept per item: `source_job_id`, `title`, `company`, `location`, `salary_text`, `experience_text`,
  `employment_type`, `posted_at`, `job_url`. No descriptions, no recruiter / contact names, no addresses,
  no applicant data. Indeed: location = the city when the ad's coordinates are within 45 km of the city
  centre, else "<state code> (outside the city)"; salary text built from the structured salary; URL =
  `https://in.indeed.com/viewjob?jk=<key>`. Naukri: location = the city when the job URL names it, else
  "(outside the city)". NCS: only the location entry naming the city is kept (pincode removed).
* Every text value was run through an e-mail / Indian phone (mobile, +91, landline, 1800) redaction; an item
  whose title or employer contained one is dropped entirely (`items_dropped_pii`; mostly NCS "DSA bank"
  ads with a recruiter's name and number in the title). The importer and parser scrub again.
* `cost_usd_est` = listed price x items in the run's dataset + one start event (256 MB). The MCP run record
  does not expose the billed amount, so this is an estimate from the actor's published pricing.

## Totals

* Runs: 123 (files: 121); estimated spend: **$0.75** of the $3.50 budget.

| city | board | runs | items fetched | items kept in file |
|---|---|---|---|---|
| ahmedabad | indeed | 6 | 117 | 117 |
| ahmedabad | naukri | 6 | 157 | 157 |
| ahmedabad | ncs | 1 | 18 | 3 |
| bhubaneswar | indeed | 6 | 33 | 33 |
| bhubaneswar | naukri | 5 | 51 | 51 |
| chennai | indeed | 6 | 156 | 156 |
| chennai | naukri | 6 | 139 | 136 |
| guwahati | indeed | 6 | 16 | 16 |
| guwahati | naukri | 5 | 85 | 83 |
| kolkata | indeed | 6 | 80 | 80 |
| kolkata | naukri | 6 | 101 | 100 |
| kolkata | ncs | 2 | 1 | 1 |
| nagpur | indeed | 6 | 37 | 36 |
| nagpur | naukri | 6 | 84 | 83 |
| pune | indeed | 7 | 242 | 227 |
| pune | naukri | 7 | 258 | 241 |
| pune | ncs | 2 | 17 | 16 |
| ranchi | indeed | 6 | 5 | 5 |
| ranchi | naukri | 5 | 39 | 39 |
| surat | indeed | 6 | 67 | 67 |
| surat | naukri | 5 | 55 | 53 |
| varanasi | indeed | 6 | 9 | 9 |
| varanasi | naukri | 5 | 22 | 22 |
| varanasi | ncs | 1 | 15 | 1 |

## Files

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0001_ncs_pune_broad.json | XkfnP5vUKuwjOf9QV | pune | ncs | 10 | 9 | $0.0309 |
| (not stored: test run, not stored) | dhQihyQKBqpXehXq7 | pune | indeed | 15 | - | $0.0025 |
| (not stored: test run, not stored) | HVroP209yBvhKmWDC | pune | naukri | 15 | - | $0.0070 |
| 0002_naukri_pune_electrician.json | WTfjywj8HcZh6JsnD | pune | naukri | 28 | 28 | $0.0122 |
| 0003_indeed_pune_electrician.json | wcTtJR3gR0OVWerAu | pune | indeed | 34 | 34 | $0.0044 |
| 0004_indeed_pune_fitter.json | YL9feawaZTZzdY9FF | pune | indeed | 48 | 48 | $0.0058 |
| 0005_indeed_pune_data_entry_operator.json | hfwa2feUs6OptU15E | pune | indeed | 36 | 36 | $0.0046 |
| 0006_indeed_pune_telecaller.json | bRsw5cVuGsIuN2LR9 | pune | indeed | 24 | 24 | $0.0034 |
| 0007_indeed_pune_accounts_assistant.json | muIhqZ3UlQtV5AcDW | pune | indeed | 29 | 29 | $0.0039 |
| 0008_indeed_pune_home_tutor.json | 9SFKbEuckdU0yeyxu | pune | indeed | 56 | 56 | $0.0066 |
| 0009_naukri_pune_fitter.json | eMNi541dfJp4WVXRg | pune | naukri | 31 | 31 | $0.0134 |
| 0010_naukri_pune_data_entry_operator.json | RnhSO5oCPJlqac2AM | pune | naukri | 45 | 45 | $0.0190 |
| 0011_naukri_pune_telecaller.json | l6d3ngfqTfKQGA6Lb | pune | naukri | 30 | 30 | $0.0130 |
| 0012_naukri_pune_accounts_assistant.json | xuf98ROLW8bExKdf8 | pune | naukri | 34 | 33 | $0.0146 |
| 0013_naukri_pune_home_tutor.json | rfhml5XdMAkdvw3ZY | pune | naukri | 75 | 74 | $0.0310 |
| 0014_indeed_ahmedabad_electrician.json | RKbjc6coVj5rmsPuO | ahmedabad | indeed | 11 | 11 | $0.0021 |
| 0015_indeed_ahmedabad_fitter.json | 9EB7WdaYmChwSWWz9 | ahmedabad | indeed | 25 | 25 | $0.0035 |
| 0016_indeed_ahmedabad_data_entry_operator.json | 1rsQXrkRL3jPw7S48 | ahmedabad | indeed | 30 | 30 | $0.0040 |
| 0017_indeed_ahmedabad_telecaller.json | o9ryCpLzgrxGhUVDN | ahmedabad | indeed | 20 | 20 | $0.0030 |
| 0018_indeed_ahmedabad_home_tutor.json | dGReESj0WYAt3TCch | ahmedabad | indeed | 15 | 15 | $0.0025 |
| 0019_naukri_ahmedabad_electrician.json | qYYxAyO6PwFoNdQOE | ahmedabad | naukri | 13 | 13 | $0.0062 |
| 0020_naukri_ahmedabad_fitter.json | VnrjYszsdaQSKTSRc | ahmedabad | naukri | 14 | 14 | $0.0066 |
| 0021_naukri_ahmedabad_data_entry_operator.json | Pdghp1MstbH3hGhRS | ahmedabad | naukri | 30 | 30 | $0.0130 |
| 0022_naukri_ahmedabad_telecaller.json | EyooojlfaI6ky7Gnf | ahmedabad | naukri | 20 | 20 | $0.0090 |
| 0023_naukri_ahmedabad_accounts_assistant.json | bGN4Bz3QgysZ6IoBd | ahmedabad | naukri | 30 | 30 | $0.0130 |
| 0024_naukri_ahmedabad_home_tutor.json | WZ1z00z9TPETNwm9L | ahmedabad | naukri | 50 | 50 | $0.0210 |
| 0025_ncs_pune_broad.json | fpHiEIsCcKYlRbpDq | pune | ncs | 7 | 7 | $0.0219 |
| 0026_indeed_ahmedabad_accounts_assistant.json | zqJuXbFDpSBe8m5dS | ahmedabad | indeed | 16 | 16 | $0.0026 |
| 0027_ncs_ahmedabad_broad.json | UARrKdzjESejzT22P | ahmedabad | ncs | 18 | 3 | $0.0548 |
| 0028_indeed_kolkata_electrician.json | MPKh1Bj3AqbCeTTgB | kolkata | indeed | 6 | 6 | $0.0016 |
| 0029_indeed_kolkata_fitter.json | YFoA6YIaDEwKRPbPX | kolkata | indeed | 5 | 5 | $0.0015 |
| 0030_indeed_kolkata_data_entry_operator.json | nbNRyscaQefWIR697 | kolkata | indeed | 30 | 30 | $0.0040 |
| 0031_indeed_kolkata_telecaller.json | zSaIfyYQXsln0yEiu | kolkata | indeed | 20 | 20 | $0.0030 |
| 0032_indeed_kolkata_accounts_assistant.json | iDwUOoEJdH3IEkLTa | kolkata | indeed | 11 | 11 | $0.0021 |
| 0033_indeed_kolkata_home_tutor.json | bvVP2nl23CzlcTTfz | kolkata | indeed | 8 | 8 | $0.0018 |
| 0034_naukri_kolkata_electrician.json | FarRCqIbHU2apeK15 | kolkata | naukri | 6 | 6 | $0.0034 |
| 0035_naukri_kolkata_fitter.json | zYglIB72i3GoNSlZS | kolkata | naukri | 3 | 3 | $0.0022 |
| 0036_naukri_kolkata_data_entry_operator.json | iSIurRImBjVpMtNPy | kolkata | naukri | 25 | 25 | $0.0110 |
| 0037_naukri_kolkata_telecaller.json | qTWkMg0glmuZaRCXc | kolkata | naukri | 20 | 20 | $0.0090 |
| 0038_naukri_kolkata_accounts_assistant.json | aZagy8dnfg269nK7S | kolkata | naukri | 22 | 22 | $0.0098 |
| 0039_naukri_kolkata_home_tutor.json | lF59ntKEgYMMGrhrs | kolkata | naukri | 25 | 24 | $0.0110 |
| 0040_ncs_kolkata_broad.json | QP6ZCgdcRinJOkfSg | kolkata | ncs | 0 | 0 | $0.0010 |
| 0041_indeed_chennai_electrician.json | u3KARn0n2IT4M731f | chennai | indeed | 31 | 31 | $0.0041 |
| 0042_indeed_chennai_fitter.json | CbRmZpuOiGIaMcl1Y | chennai | indeed | 40 | 40 | $0.0050 |
| 0043_indeed_chennai_data_entry_operator.json | yu9mgElGVn1gm0NJB | chennai | indeed | 26 | 26 | $0.0036 |
| 0044_indeed_chennai_telecaller.json | whOxaWFQAwjw0lx63 | chennai | indeed | 20 | 20 | $0.0030 |
| 0045_indeed_chennai_accounts_assistant.json | hAZLpcxHFGe4SGys1 | chennai | indeed | 30 | 30 | $0.0040 |
| 0046_indeed_chennai_home_tutor.json | dxZhyBrYgeM6M4fP4 | chennai | indeed | 9 | 9 | $0.0019 |
| 0047_naukri_chennai_electrician.json | wHSPxm0qNoqYCLKH6 | chennai | naukri | 30 | 30 | $0.0130 |
| 0048_naukri_chennai_fitter.json | jSPltwYFzXr13xaBG | chennai | naukri | 24 | 23 | $0.0106 |
| 0049_naukri_chennai_data_entry_operator.json | dsKPNx83zm06da9h0 | chennai | naukri | 25 | 25 | $0.0110 |
| 0050_naukri_chennai_telecaller.json | OkrGRZJ7vqPczLNTL | chennai | naukri | 20 | 20 | $0.0090 |
| 0051_naukri_chennai_home_tutor.json | MIJmyFHyXRk7sDHGB | chennai | naukri | 15 | 15 | $0.0070 |
| 0052_indeed_nagpur_electrician.json | ZmdlkN6X6SCONXcUG | nagpur | indeed | 3 | 3 | $0.0013 |
| 0053_indeed_nagpur_data_entry_operator.json | ekvHRFxH9TmwunG6g | nagpur | indeed | 8 | 8 | $0.0018 |
| 0054_indeed_nagpur_home_tutor.json | RU1UFzYswO1GMSj8a | nagpur | indeed | 1 | 1 | $0.0011 |
| 0055_naukri_nagpur_fitter.json | AHcCJiBqqJD5Ps1no | nagpur | naukri | 6 | 6 | $0.0034 |
| 0056_naukri_nagpur_data_entry_operator.json | ecYwJZNdrxtBXgGQq | nagpur | naukri | 25 | 24 | $0.0110 |
| 0057_naukri_nagpur_telecaller.json | oD6I6OkbUjbNycdnl | nagpur | naukri | 20 | 20 | $0.0090 |
| 0058_naukri_nagpur_accounts_assistant.json | qJCTRmLW7HaRWb2at | nagpur | naukri | 12 | 12 | $0.0058 |
| 0059_naukri_nagpur_home_tutor.json | m8CfCOulqbgZJma2r | nagpur | naukri | 15 | 15 | $0.0070 |
| 0060_indeed_nagpur_telecaller.json | P3MNzlBmw3zExZQF2 | nagpur | indeed | 18 | 17 | $0.0028 |
| 0061_indeed_nagpur_accounts_assistant.json | UFBwSeY94bPLNDgqB | nagpur | indeed | 5 | 5 | $0.0015 |
| 0062_naukri_nagpur_electrician.json | 3MrvQnvTkHX9NPleH | nagpur | naukri | 6 | 6 | $0.0034 |
| 0063_naukri_chennai_accounts_assistant.json | 497w9IRmI6Ak0woeY | chennai | naukri | 25 | 23 | $0.0110 |
| 0064_ncs_kolkata_broad.json | qWsPgkAXNwqxBhjKw | kolkata | ncs | 1 | 1 | $0.0040 |
| 0065_indeed_surat_electrician.json | 9bxV3mMFGjFmNNgJn | surat | indeed | 3 | 3 | $0.0013 |
| 0066_indeed_surat_fitter.json | 4yAIHOWagWNZwyQhS | surat | indeed | 7 | 7 | $0.0017 |
| 0067_indeed_surat_data_entry_operator.json | A4vEpHE8XQja4CNo8 | surat | indeed | 19 | 19 | $0.0029 |
| 0068_indeed_surat_accounts_assistant.json | VsQKu9YVQxA14D7dX | surat | indeed | 12 | 12 | $0.0022 |
| 0069_indeed_surat_home_tutor.json | CN58hA7NCOPKUIUio | surat | indeed | 7 | 7 | $0.0017 |
| 0070_naukri_surat_electrician.json | cJvh4I9jdCZV8cK6o | surat | naukri | 6 | 6 | $0.0034 |
| 0071_naukri_surat_data_entry_operator.json | DUAWccMxrD6G6vicV | surat | naukri | 20 | 19 | $0.0090 |
| 0072_naukri_surat_telecaller.json | 2ADilMSK4wAPv0tcO | surat | naukri | 20 | 19 | $0.0090 |
| 0073_naukri_surat_accounts_assistant.json | AIuEYFhzjRw2k1F2M | surat | naukri | 5 | 5 | $0.0030 |
| 0074_indeed_nagpur_fitter.json | 7fiqkVK4PhsdTNDXJ | nagpur | indeed | 2 | 2 | $0.0012 |
| 0075_indeed_surat_telecaller.json | F2dqP5sYONIT8XYop | surat | indeed | 19 | 19 | $0.0029 |
| 0076_naukri_surat_fitter.json | Uu2wZrbEA3vZdxIDv | surat | naukri | 4 | 4 | $0.0026 |
| 0077_ncs_varanasi_broad.json | NEPCMNrlyjMQS2slP | varanasi | ncs | 15 | 1 | $0.0459 |
| 0078_indeed_varanasi_electrician.json | ZVWlZgMUno56IgNBe | varanasi | indeed | 1 | 1 | $0.0011 |
| 0079_indeed_varanasi_fitter.json | ynnZcZFelZZHzbPoI | varanasi | indeed | 0 | 0 | $0.0010 |
| 0080_indeed_varanasi_data_entry_operator.json | m4Kdt4VPXRStvw1MT | varanasi | indeed | 2 | 2 | $0.0012 |
| 0081_indeed_varanasi_telecaller.json | OZ04qpktH2eusChbK | varanasi | indeed | 6 | 6 | $0.0016 |
| 0082_indeed_varanasi_accounts_assistant.json | poXK6nLzxQzn4p8oZ | varanasi | indeed | 0 | 0 | $0.0010 |
| 0083_indeed_varanasi_home_tutor.json | 0zJcxX9PXPncuOEkz | varanasi | indeed | 0 | 0 | $0.0010 |
| 0084_naukri_varanasi_electrician.json | Qux48OmPcWoWzFr21 | varanasi | naukri | 2 | 2 | $0.0018 |
| 0085_naukri_varanasi_fitter.json | mAKQT5beihT1wwfOn | varanasi | naukri | 5 | 5 | $0.0030 |
| 0086_naukri_varanasi_data_entry_operator.json | bg9sSxXDRt92pYlfb | varanasi | naukri | 2 | 2 | $0.0018 |
| 0087_naukri_varanasi_telecaller.json | eBvyBkpVUdJFnL29b | varanasi | naukri | 10 | 10 | $0.0050 |
| 0088_naukri_varanasi_accounts_assistant.json | 755stNcUpczv2wb2s | varanasi | naukri | 3 | 3 | $0.0022 |
| 0089_indeed_ranchi_electrician.json | SZjhNcNKN5dGGaGoi | ranchi | indeed | 0 | 0 | $0.0010 |
| 0090_indeed_ranchi_fitter.json | L2KHqVt0aMNmLHIPH | ranchi | indeed | 0 | 0 | $0.0010 |
| 0091_indeed_ranchi_data_entry_operator.json | xIRzIL9HhJbVy22HH | ranchi | indeed | 0 | 0 | $0.0010 |
| 0092_indeed_ranchi_telecaller.json | pqTJHBIXHKXfjXTXH | ranchi | indeed | 5 | 5 | $0.0015 |
| 0093_indeed_ranchi_accounts_assistant.json | tqDTrbZpiZ2t1XtFg | ranchi | indeed | 0 | 0 | $0.0010 |
| 0094_indeed_ranchi_home_tutor.json | VNWRkwKml3SnLVJJL | ranchi | indeed | 0 | 0 | $0.0010 |
| 0095_naukri_ranchi_electrician.json | N9NmyIuuyiUTMhxzg | ranchi | naukri | 1 | 1 | $0.0014 |
| 0096_naukri_ranchi_fitter.json | aUB3IqKZaNIwO8mql | ranchi | naukri | 3 | 3 | $0.0022 |
| 0097_naukri_ranchi_data_entry_operator.json | 1kDBZoPac324Oq7wl | ranchi | naukri | 10 | 10 | $0.0050 |
| 0098_naukri_ranchi_telecaller.json | LSmsA2FHdbWWuIlfF | ranchi | naukri | 20 | 20 | $0.0090 |
| 0099_naukri_ranchi_accounts_assistant.json | KtnPTkTGq7Ci10F7I | ranchi | naukri | 5 | 5 | $0.0030 |
| 0100_indeed_bhubaneswar_electrician.json | dFG5xh6GctCmJ0zEI | bhubaneswar | indeed | 6 | 6 | $0.0016 |
| 0101_indeed_bhubaneswar_fitter.json | UTAzNKLZA5i5nFVc9 | bhubaneswar | indeed | 4 | 4 | $0.0014 |
| 0102_indeed_bhubaneswar_data_entry_operator.json | m1z4uDdm4jGqMPrjD | bhubaneswar | indeed | 15 | 15 | $0.0025 |
| 0103_indeed_bhubaneswar_telecaller.json | yOJ2v35Bqu7bOFpkn | bhubaneswar | indeed | 7 | 7 | $0.0017 |
| 0104_indeed_bhubaneswar_accounts_assistant.json | 5hxZtBZBrXqIv4oDJ | bhubaneswar | indeed | 1 | 1 | $0.0011 |
| 0105_indeed_bhubaneswar_home_tutor.json | eOqhbN60a4FAZeCGP | bhubaneswar | indeed | 0 | 0 | $0.0010 |
| 0106_naukri_bhubaneswar_electrician.json | nknysIKhtsqedDooU | bhubaneswar | naukri | 2 | 2 | $0.0018 |
| 0107_naukri_bhubaneswar_fitter.json | vdM9ffOEkDouQGLMz | bhubaneswar | naukri | 2 | 2 | $0.0018 |
| 0108_naukri_bhubaneswar_data_entry_operator.json | h0f9xrxZqljGExgY9 | bhubaneswar | naukri | 21 | 21 | $0.0094 |
| 0109_naukri_bhubaneswar_telecaller.json | WgNTkT6tN9TKbzemV | bhubaneswar | naukri | 20 | 20 | $0.0090 |
| 0110_naukri_bhubaneswar_accounts_assistant.json | ec1JgVaeZU6dcgw7Q | bhubaneswar | naukri | 6 | 6 | $0.0034 |
| 0111_indeed_guwahati_electrician.json | nwZOfLfMrywOVXjLk | guwahati | indeed | 4 | 4 | $0.0014 |
| 0112_indeed_guwahati_fitter.json | EmShclngwvXv9hV5W | guwahati | indeed | 2 | 2 | $0.0012 |
| 0113_indeed_guwahati_data_entry_operator.json | OIwnuP1SPzvvfGuyp | guwahati | indeed | 4 | 4 | $0.0014 |
| 0114_indeed_guwahati_telecaller.json | s7IyAFnkl9aMhIk2g | guwahati | indeed | 3 | 3 | $0.0013 |
| 0115_indeed_guwahati_accounts_assistant.json | I70cs30o9j7K891AU | guwahati | indeed | 1 | 1 | $0.0011 |
| 0116_indeed_guwahati_home_tutor.json | 470cPhs38CULSbrS7 | guwahati | indeed | 2 | 2 | $0.0012 |
| 0117_naukri_guwahati_electrician.json | x8bf8wAVeq4Mmntvb | guwahati | naukri | 30 | 29 | $0.0130 |
| 0118_naukri_guwahati_fitter.json | gE54C7RxIYou99Jfp | guwahati | naukri | 30 | 30 | $0.0130 |
| 0119_naukri_guwahati_data_entry_operator.json | vhUv6D4U6eh0UsGcl | guwahati | naukri | 1 | 1 | $0.0014 |
| 0120_naukri_guwahati_telecaller.json | 29QQmAMRYXEbj5GAH | guwahati | naukri | 20 | 19 | $0.0090 |
| 0121_naukri_guwahati_accounts_assistant.json | tIW7wx9yeIu06bPI9 | guwahati | naukri | 4 | 4 | $0.0026 |

## Agra (added 2026-10-01, same method and fields as above)

| file | run | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|
| 0122_indeed_agra_electrician.json | vvkl2jAX3VjHn8n3r | indeed | 1 | 1 | $0.0011 |
| 0123_indeed_agra_fitter.json | 9U7IA7oiTx9hAREUZ | indeed | 0 | 0 | $0.0010 |
| 0124_indeed_agra_data_entry_operator.json | RsDfq8eX6hi7OLblE | indeed | 6 | 6 | $0.0016 |
| 0125_indeed_agra_telecaller.json | QqAgxWDxvctT1Zyg8 | indeed | 5 | 5 | $0.0015 |
| 0126_indeed_agra_accounts_assistant.json | BxsDGKRkGWGSZ2ULe | indeed | 4 | 4 | $0.0014 |
| 0127_indeed_agra_home_tutor.json | y9Hufze9AYh5euawx | indeed | 0 | 0 | $0.0010 |
| 0128_naukri_agra_electrician.json | AwPbrUYnSDqoxabRZ | naukri | 1 | 1 | $0.0014 |
| 0129_naukri_agra_fitter.json | mJT28sff2k9nf8xLN | naukri | 3 | 3 | $0.0022 |
| 0130_naukri_agra_data_entry_operator.json | ee90zvsZWhXd5Maoa | naukri | 2 | 2 | $0.0018 |
| 0131_naukri_agra_telecaller.json | 96rPAlLmXfgoagHsK | naukri | 20 | 19 | $0.0090 |
| 0132_naukri_agra_accounts_assistant.json | rYdP8h3bn4sqOAcXt | naukri | 1 | 1 | $0.0014 |
| 0133_naukri_agra_home_tutor.json | JgkOKNQmZnXZMusE9 | naukri | 11 | 10 | $0.0054 |

Agra estimated spend: **$0.029**.
