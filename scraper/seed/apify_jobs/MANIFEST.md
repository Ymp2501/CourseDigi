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

# Deeper collection (2026-10-02/03, owner decision: up to $1.50)

Same actors, queries, fields and redaction as above; Indeed limit 100 per query group, Naukri 50 (8 big cities) or 25. Five parallel workers (A-E). After conversion, 22 items whose employer was a private person's name were removed by hand review (counted in `items_dropped_pii`).

## Deeper collection, worker A (2026-10-02)

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0134_indeed_delhi_electrician.json | 5Rq4d9o6ZWwUoTJkW | delhi | indeed | 14 | 14 | $0.0024 |
| 0135_indeed_delhi_fitter.json | h7kJvOrFB82C6i05U | delhi | indeed | 7 | 7 | $0.0017 |
| 0136_indeed_delhi_telecaller.json | wgUbRZcNDfav9pQNX | delhi | indeed | 56 | 56 | $0.0066 |
| 0137_indeed_delhi_home_tutor.json | qaibwzjviu8LuyJrr | delhi | indeed | 30 | 30 | $0.0040 |
| 0138_naukri_delhi_fitter.json | B2ZcfbiFrIQQZL4aK | delhi | naukri | 19 | 19 | $0.0086 |
| 0139_naukri_delhi_accounts_assistant.json | a8Z409yU3R9855BIp | delhi | naukri | 50 | 50 | $0.0210 |
| 0140_indeed_delhi_data_entry_operator.json | DJHmHtiXJ3khcxrGj | delhi | indeed | 25 | 25 | $0.0035 |
| 0141_indeed_delhi_accounts_assistant.json | mMS8CVOaeceolYQI1 | delhi | indeed | 16 | 16 | $0.0026 |
| 0142_naukri_delhi_electrician.json | HVsPN4bLknJbY1HMJ | delhi | naukri | 16 | 16 | $0.0074 |
| 0143_naukri_delhi_data_entry_operator.json | G84DRDBoeTYvKND4L | delhi | naukri | 50 | 50 | $0.0210 |
| 0144_naukri_delhi_home_tutor.json | 1bGfML82Su3Kc2PbX | delhi | naukri | 50 | 50 | $0.0210 |
| 0145_naukri_delhi_telecaller.json | jL03BudcnSoofRSFM | delhi | naukri | 50 | 50 | $0.0210 |
| 0146_indeed_mumbai_electrician.json | EzKLHDgIkzTanWa8c | mumbai | indeed | 23 | 23 | $0.0033 |
| 0147_indeed_mumbai_fitter.json | Nm2DPHmPAzUHyA8f0 | mumbai | indeed | 25 | 25 | $0.0035 |
| 0148_indeed_mumbai_data_entry_operator.json | CPEjo1Gun8R45a4Wj | mumbai | indeed | 94 | 94 | $0.0104 |
| 0149_indeed_mumbai_telecaller.json | f8OwAcLWj2L8wuPSH | mumbai | indeed | 72 | 72 | $0.0082 |
| 0150_indeed_mumbai_home_tutor.json | trbzzXeIhahfamjdV | mumbai | indeed | 54 | 54 | $0.0064 |
| 0151_naukri_mumbai_electrician.json | uO1X2JZuwrvNtiJlv | mumbai | naukri | 22 | 22 | $0.0098 |
| 0152_indeed_mumbai_accounts_assistant.json | SgnYdVziQLg5RN8Xx | mumbai | indeed | 55 | 55 | $0.0065 |
| 0153_naukri_mumbai_fitter.json | nG4LgsEDVM0k27vgU | mumbai | naukri | 19 | 19 | $0.0086 |
| 0154_naukri_mumbai_data_entry_operator.json | Wxt6GPjEua4kMQZri | mumbai | naukri | 50 | 50 | $0.0210 |
| 0155_naukri_mumbai_telecaller.json | RD0YuFPdMnMHdYCjR | mumbai | naukri | 50 | 50 | $0.0210 |
| 0156_naukri_mumbai_accounts_assistant.json | FBtRWi9MunyOJeNmQ | mumbai | naukri | 50 | 50 | $0.0210 |
| 0157_naukri_mumbai_home_tutor.json | r2Luwh1sMXwZnAaKB | mumbai | naukri | 50 | 50 | $0.0210 |
| 0158_indeed_bengaluru_electrician.json | fU7UAROAVSZafxlP1 | bengaluru | indeed | 17 | 17 | $0.0027 |
| 0159_indeed_bengaluru_fitter.json | 0McsjQplhWsNSwURH | bengaluru | indeed | 20 | 20 | $0.0030 |
| 0160_indeed_bengaluru_data_entry_operator.json | o3hGYUcIEdMCoooqt | bengaluru | indeed | 27 | 27 | $0.0037 |
| 0161_indeed_bengaluru_telecaller.json | VNfDVQve77Z1nDhul | bengaluru | indeed | 44 | 44 | $0.0054 |
| 0162_indeed_bengaluru_accounts_assistant.json | G6uk4Aj4L8bg8fYL2 | bengaluru | indeed | 14 | 14 | $0.0024 |
| 0163_indeed_bengaluru_home_tutor.json | CAL4QTDWDs9zz1lOP | bengaluru | indeed | 20 | 20 | $0.0030 |
| 0164_naukri_bengaluru_electrician.json | 1bePqlDNcLA5qcsuk | bengaluru | naukri | 23 | 23 | $0.0102 |
| 0165_naukri_bengaluru_fitter.json | ZpId69HMNLfxGFVlf | bengaluru | naukri | 26 | 26 | $0.0114 |
| 0166_naukri_bengaluru_telecaller.json | HeVMHCV5vr6IhdVzU | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0167_naukri_bengaluru_data_entry_operator.json | ZZObSkHcws5nOP4CT | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0168_naukri_bengaluru_accounts_assistant.json | KJ0TI1pTXZO5ePfdQ | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0169_naukri_bengaluru_home_tutor.json | PjqEJiHh7dXLsv4gl | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0170_indeed_hyderabad_electrician.json | OB2qXpC8nh1QZppgl | hyderabad | indeed | 15 | 15 | $0.0025 |
| 0171_indeed_hyderabad_fitter.json | UXesHCmtFKBArPWwz | hyderabad | indeed | 13 | 13 | $0.0023 |
| 0172_indeed_hyderabad_data_entry_operator.json | rTvbv28cpcpSN11vl | hyderabad | indeed | 12 | 12 | $0.0022 |
| 0173_indeed_hyderabad_telecaller.json | Y143kEaQzq2ybLoF5 | hyderabad | indeed | 27 | 27 | $0.0037 |
| 0174_indeed_hyderabad_accounts_assistant.json | 21JyoRphQtoZjzV04 | hyderabad | indeed | 8 | 8 | $0.0018 |
| 0175_indeed_hyderabad_home_tutor.json | 0hKcePFVpu11yBqtA | hyderabad | indeed | 7 | 7 | $0.0017 |

Worker A estimated spend: **$0.402**.

## Deeper collection, worker B (2026-10-02)

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0200_indeed_patna_electrician.json | QhdDIk8nwcXw0b2Xd | patna | indeed | 2 | 2 | $0.0012 |
| 0201_indeed_patna_data_entry_operator.json | QVeo5Dte6EQPq56pC | patna | indeed | 25 | 25 | $0.0035 |
| 0202_indeed_patna_accounts_assistant.json | hdnCNzkcm9VubogyK | patna | indeed | 2 | 2 | $0.0012 |
| 0203_indeed_patna_home_tutor.json | kvT8DcvNzEQc1B5Zw | patna | indeed | 3 | 3 | $0.0013 |
| 0204_naukri_patna_electrician.json | yGJIiNJOpAVE2Xnbu | patna | naukri | 1 | 1 | $0.0014 |
| 0205_naukri_patna_accounts_assistant.json | itaN63AaGYxkGH5CH | patna | naukri | 4 | 4 | $0.0026 |
| 0206_naukri_patna_home_tutor.json | aBoQjOfZLq7E8UE1h | patna | naukri | 7 | 7 | $0.0038 |
| 0207_indeed_patna_fitter.json | kAzm3Xt7JkTEnn6Nj | patna | indeed | 0 | 0 | $0.0010 |
| 0208_indeed_patna_telecaller.json | s90DJW0gH6vrlk1Fy | patna | indeed | 11 | 11 | $0.0021 |
| 0209_naukri_patna_fitter.json | 4gbzxq8cghUfoDiiQ | patna | naukri | 2 | 2 | $0.0018 |
| 0210_naukri_patna_telecaller.json | ETrX9gpXZy2WjMUht | patna | naukri | 16 | 16 | $0.0074 |
| 0211_naukri_patna_data_entry_operator.json | sGzgKvblzqpTlfYSm | patna | naukri | 5 | 5 | $0.0030 |
| 0212_indeed_bhopal_electrician.json | SsWm1XJMYQw6T2U5J | bhopal | indeed | 0 | 0 | $0.0010 |
| 0213_indeed_bhopal_fitter.json | RWycMaLAgFL3SmTey | bhopal | indeed | 0 | 0 | $0.0010 |
| 0214_indeed_bhopal_telecaller.json | cN0QSHFhgWInSYS9m | bhopal | indeed | 12 | 12 | $0.0022 |
| 0215_indeed_bhopal_accounts_assistant.json | jEwrqfNJu3FdffVz5 | bhopal | indeed | 1 | 1 | $0.0011 |
| 0216_indeed_bhopal_home_tutor.json | hRacc5W1RTK5mxC8p | bhopal | indeed | 2 | 2 | $0.0012 |
| 0217_indeed_bhopal_data_entry_operator.json | mq7zo2jbd6s4YmU5i | bhopal | indeed | 5 | 5 | $0.0015 |
| 0218_naukri_bhopal_electrician.json | wfxwWX9rGVLuZoHhP | bhopal | naukri | 1 | 1 | $0.0014 |
| 0219_naukri_bhopal_fitter.json | XTiOrnTG8WZkcMDC0 | bhopal | naukri | 1 | 1 | $0.0014 |
| 0220_naukri_bhopal_data_entry_operator.json | GeSJQTmozVjvrKDmD | bhopal | naukri | 12 | 12 | $0.0058 |
| 0221_naukri_bhopal_telecaller.json | Zajd7yeTNOQ8PpOR1 | bhopal | naukri | 28 | 28 | $0.0122 |
| 0222_naukri_bhopal_accounts_assistant.json | UgSFHTwDTIwVVtnBe | bhopal | naukri | 2 | 2 | $0.0018 |
| 0223_naukri_bhopal_home_tutor.json | Tn1N9jnIKtuuOhtjv | bhopal | naukri | 16 | 16 | $0.0074 |
| 0224_indeed_indore_electrician.json | nLcJCMYzZbfL6E8C5 | indore | indeed | 3 | 3 | $0.0013 |
| 0225_indeed_indore_fitter.json | RSoJrJgOUq0p1Fiva | indore | indeed | 2 | 2 | $0.0012 |
| 0226_indeed_indore_data_entry_operator.json | ammsoeXfEDtkG6WNO | indore | indeed | 12 | 12 | $0.0022 |
| 0227_indeed_indore_telecaller.json | tG8aAvIoXGcxseeMb | indore | indeed | 14 | 14 | $0.0024 |
| 0228_indeed_indore_accounts_assistant.json | EtYHtTHfDdFb0cgcD | indore | indeed | 4 | 4 | $0.0014 |
| 0229_indeed_indore_home_tutor.json | i0vcIafJkLOsdLnWg | indore | indeed | 6 | 6 | $0.0016 |
| 0230_naukri_indore_electrician.json | hWdsKWbdCtcYBqC0v | indore | naukri | 3 | 3 | $0.0022 |
| 0231_naukri_indore_fitter.json | htl5XHFhtPiHk13QD | indore | naukri | 4 | 4 | $0.0026 |
| 0232_naukri_indore_data_entry_operator.json | SHt2mdJ3V0OTCvIvP | indore | naukri | 36 | 36 | $0.0154 |
| 0233_naukri_indore_telecaller.json | u4UafEInOI06PFuz6 | indore | naukri | 50 | 50 | $0.0210 |
| 0234_naukri_indore_accounts_assistant.json | iEsV9hcfqmUqibmwv | indore | naukri | 7 | 7 | $0.0038 |
| 0235_naukri_indore_home_tutor.json | s7949pMfPsR6Lt1Rj | indore | naukri | 34 | 34 | $0.0146 |
| 0236_indeed_kanpur_electrician.json | fhDap6eUiwen0oXc6 | kanpur | indeed | 2 | 2 | $0.0012 |
| 0237_indeed_kanpur_fitter.json | tAR7ZwzmqbXeOXQcE | kanpur | indeed | 0 | 0 | $0.0010 |
| 0238_indeed_kanpur_data_entry_operator.json | nQey3ZQDcbF7ckdvJ | kanpur | indeed | 9 | 9 | $0.0019 |
| 0239_indeed_kanpur_telecaller.json | wP3OAh8oANvidy60x | kanpur | indeed | 24 | 24 | $0.0034 |
| 0240_indeed_kanpur_accounts_assistant.json | mJNyBJxWFMGfePBQh | kanpur | indeed | 4 | 4 | $0.0014 |
| 0241_indeed_kanpur_home_tutor.json | 6onQuM7V9pAGJQjF9 | kanpur | indeed | 2 | 2 | $0.0012 |
| 0242_naukri_kanpur_electrician.json | 4LuY8Q38uKj6ZsOxY | kanpur | naukri | 2 | 2 | $0.0018 |
| 0243_naukri_kanpur_fitter.json | 0TnSZ685oMIWdObof | kanpur | naukri | 5 | 5 | $0.0030 |
| 0244_naukri_kanpur_data_entry_operator.json | l8dgeq16iQ1EyxuNZ | kanpur | naukri | 4 | 4 | $0.0026 |
| 0245_naukri_kanpur_telecaller.json | qMUsFf2Z8oiXFFPuz | kanpur | naukri | 21 | 21 | $0.0094 |
| 0246_naukri_kanpur_accounts_assistant.json | xDeiYXJ7L7pyEog6b | kanpur | naukri | 1 | 1 | $0.0014 |
| 0247_naukri_kanpur_home_tutor.json | VayArVJwllfgaV5qE | kanpur | naukri | 12 | 12 | $0.0058 |

Worker B estimated spend: **$0.172**.

## Deeper collection, worker C (2026-10-02)

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0300_indeed_pune_electrician.json | kteek9WeVlscmJF55 | pune | indeed | 16 | 16 | $0.0026 |
| 0301_indeed_pune_fitter.json | 2sfafeuNMyUXI1Nd5 | pune | indeed | 14 | 14 | $0.0024 |
| 0302_indeed_pune_data_entry_operator.json | Ya4qybIanGJ6vKEUm | pune | indeed | 53 | 53 | $0.0063 |
| 0303_indeed_pune_telecaller.json | VVnbkgQaKztmco546 | pune | indeed | 33 | 33 | $0.0043 |
| 0304_indeed_pune_accounts_assistant.json | uv3PXxAyrKt5UbBWs | pune | indeed | 17 | 17 | $0.0027 |
| 0305_naukri_pune_telecaller.json | pGhwqKorkTLhyUrrX | pune | naukri | 25 | 25 | $0.0110 |
| 0306_naukri_pune_accounts_assistant.json | xVOasHXDeIfNDwMas | pune | naukri | 25 | 24 | $0.0110 |
| 0307_indeed_pune_home_tutor.json | Jr1K7Bwkeanr5m7Mv | pune | indeed | 7 | 7 | $0.0017 |
| 0308_naukri_pune_electrician.json | 8wYgebwSSYktQfCEF | pune | naukri | 25 | 25 | $0.0110 |
| 0309_naukri_pune_fitter.json | xL51oo2gThpXzmOGN | pune | naukri | 25 | 25 | $0.0110 |
| 0310_naukri_pune_home_tutor.json | 0ztosHycGJiPKHvvH | pune | naukri | 25 | 25 | $0.0110 |
| 0311_naukri_pune_data_entry_operator.json | TD0tFMv0w0YrTK6Xc | pune | naukri | 25 | 25 | $0.0110 |
| 0312_indeed_chennai_electrician.json | w3LCjWp9VSzyfIhKe | chennai | indeed | 35 | 35 | $0.0045 |
| 0313_indeed_chennai_telecaller.json | F9Nn728dHnpi0QeSn | chennai | indeed | 51 | 51 | $0.0061 |
| 0314_indeed_chennai_fitter.json | DTSwt9ogL2cGQ3HLb | chennai | indeed | 39 | 39 | $0.0049 |
| 0315_indeed_chennai_data_entry_operator.json | dNlCAMdXFnQzdChlJ | chennai | indeed | 23 | 23 | $0.0033 |
| 0316_indeed_chennai_accounts_assistant.json | WftvE1oU9yGYbXmGr | chennai | indeed | 31 | 31 | $0.0041 |
| 0317_indeed_chennai_home_tutor.json | 0wh5B0pzfHfFvOhrC | chennai | indeed | 11 | 11 | $0.0021 |
| 0318_naukri_chennai_electrician.json | up1ZY4fRpaFlbGJpS | chennai | naukri | 25 | 25 | $0.0110 |
| 0319_naukri_chennai_fitter.json | N5BJ7dRX7kVpHbffn | chennai | naukri | 21 | 21 | $0.0094 |
| 0320_naukri_chennai_data_entry_operator.json | i1Ve5H59btXv0Lskf | chennai | naukri | 25 | 25 | $0.0110 |
| 0321_naukri_chennai_accounts_assistant.json | naVyMCVjkgjoh1yRj | chennai | naukri | 25 | 23 | $0.0110 |
| 0322_naukri_chennai_home_tutor.json | W978xytKwFuIVfkM4 | chennai | naukri | 25 | 25 | $0.0110 |
| 0323_naukri_chennai_telecaller.json | OeeCpbqI7X6V1iqa6 | chennai | naukri | 25 | 25 | $0.0110 |
| 0324_indeed_ahmedabad_electrician.json | BrLZEnoTLYRiUxTNh | ahmedabad | indeed | 12 | 12 | $0.0022 |
| 0325_indeed_ahmedabad_fitter.json | O9QhQIDaRvtJam0IG | ahmedabad | indeed | 28 | 28 | $0.0038 |
| 0326_indeed_ahmedabad_accounts_assistant.json | o5Y0anSTMdvafB6hl | ahmedabad | indeed | 15 | 15 | $0.0025 |
| 0327_indeed_ahmedabad_telecaller.json | k2K6DgIWe0gJnqQzf | ahmedabad | indeed | 47 | 47 | $0.0057 |
| 0328_indeed_ahmedabad_home_tutor.json | 2grgepVKCL79zp8Pu | ahmedabad | indeed | 16 | 16 | $0.0026 |
| 0329_indeed_ahmedabad_data_entry_operator.json | g1cC4Y7RiumxHEUtp | ahmedabad | indeed | 43 | 43 | $0.0053 |
| 0330_naukri_ahmedabad_electrician.json | I3t1AVFCFA171Dbka | ahmedabad | naukri | 12 | 12 | $0.0058 |
| 0331_naukri_ahmedabad_fitter.json | 3Epmkar7BEHL14MgI | ahmedabad | naukri | 17 | 17 | $0.0078 |
| 0332_naukri_ahmedabad_data_entry_operator.json | 7zZ89iOIPx7gRlAPI | ahmedabad | naukri | 25 | 25 | $0.0110 |
| 0333_naukri_ahmedabad_telecaller.json | kPJ62hP9rMgqfJjZC | ahmedabad | naukri | 25 | 25 | $0.0110 |
| 0334_naukri_ahmedabad_home_tutor.json | 4SNujzrOIPnWTWNcb | ahmedabad | naukri | 25 | 25 | $0.0110 |
| 0335_naukri_ahmedabad_accounts_assistant.json | rCvhMo2Jnd6YBKV28 | ahmedabad | naukri | 25 | 25 | $0.0110 |
| 0336_indeed_kolkata_electrician.json | QbjF3mqPZZo5inAfk | kolkata | indeed | 6 | 6 | $0.0016 |
| 0337_indeed_kolkata_fitter.json | W5aGOd0fSBHhm49Cz | kolkata | indeed | 6 | 6 | $0.0016 |
| 0338_indeed_kolkata_data_entry_operator.json | dsVz4q7IohVlRF94z | kolkata | indeed | 35 | 35 | $0.0045 |
| 0339_indeed_kolkata_telecaller.json | Qbaqfi30DPeKygPmY | kolkata | indeed | 34 | 34 | $0.0044 |
| 0340_indeed_kolkata_accounts_assistant.json | nPq8ljDbPPO6fPizx | kolkata | indeed | 9 | 9 | $0.0019 |
| 0341_indeed_kolkata_home_tutor.json | cKmnVULBELiW4R6c7 | kolkata | indeed | 10 | 10 | $0.0020 |
| 0342_naukri_kolkata_electrician.json | G1BtN9RS0wqiwjeDT | kolkata | naukri | 7 | 7 | $0.0038 |
| 0343_naukri_kolkata_fitter.json | YbCpmUX3Qyk7ymNFE | kolkata | naukri | 3 | 3 | $0.0022 |
| 0344_naukri_kolkata_data_entry_operator.json | HOArDFlKgI1pWoayR | kolkata | naukri | 25 | 24 | $0.0110 |
| 0345_naukri_kolkata_telecaller.json | aec4ifLXSlhMjUP4x | kolkata | naukri | 25 | 25 | $0.0110 |
| 0346_naukri_kolkata_accounts_assistant.json | pu3xvviGyFGCznUyU | kolkata | naukri | 21 | 21 | $0.0094 |
| 0347_naukri_kolkata_home_tutor.json | DgcPya1gBgzKozGHX | kolkata | naukri | 25 | 25 | $0.0110 |

Worker C estimated spend: **$0.320**.

## Deeper collection, worker D (2026-10-02)

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0400_indeed_nagpur_electrician.json | AYXQhwIhKwtxb0n5V | nagpur | indeed | 2 | 2 | $0.0012 |
| 0401_indeed_nagpur_fitter.json | R7YlvJFDcRNOn0am8 | nagpur | indeed | 3 | 3 | $0.0013 |
| 0402_indeed_nagpur_telecaller.json | 3LPvjuAtzkSs2EPlx | nagpur | indeed | 10 | 9 | $0.0020 |
| 0403_indeed_nagpur_accounts_assistant.json | 5yqnwmnzKYLxR6SLK | nagpur | indeed | 4 | 4 | $0.0014 |
| 0404_indeed_nagpur_home_tutor.json | 3abUfrYEprnHBVaQk | nagpur | indeed | 2 | 2 | $0.0012 |
| 0405_naukri_nagpur_electrician.json | u8ava3mA5rOmZlkx8 | nagpur | naukri | 6 | 6 | $0.0034 |
| 0406_indeed_nagpur_data_entry_operator.json | J78H21HffSLa33gLs | nagpur | indeed | 8 | 8 | $0.0018 |
| 0407_naukri_nagpur_fitter.json | 7LtyVvC1pnnVYmN7l | nagpur | naukri | 6 | 6 | $0.0034 |
| 0408_naukri_nagpur_data_entry_operator.json | Woh7zqQoYcBOblJxi | nagpur | naukri | 25 | 24 | $0.0110 |
| 0409_naukri_nagpur_telecaller.json | xqLHztpK2YymepagK | nagpur | naukri | 25 | 25 | $0.0110 |
| 0410_naukri_nagpur_accounts_assistant.json | 88aiDedeNOSAUj0WK | nagpur | naukri | 10 | 10 | $0.0050 |
| 0411_naukri_nagpur_home_tutor.json | 7ddxNtl6Hi9fc3Ugz | nagpur | naukri | 25 | 25 | $0.0110 |
| 0412_indeed_bhubaneswar_electrician.json | riRforYQqT77yhos8 | bhubaneswar | indeed | 4 | 4 | $0.0014 |
| 0413_indeed_bhubaneswar_fitter.json | 5efcVA8yAZW2XiI2t | bhubaneswar | indeed | 4 | 4 | $0.0014 |
| 0414_indeed_bhubaneswar_data_entry_operator.json | 8fCO0N2YZUAmHeuOU | bhubaneswar | indeed | 15 | 15 | $0.0025 |
| 0415_indeed_bhubaneswar_telecaller.json | AbjbezgCFAinhIKPV | bhubaneswar | indeed | 7 | 7 | $0.0017 |
| 0416_indeed_bhubaneswar_accounts_assistant.json | IdvuDw6mDaZ4Rtbm8 | bhubaneswar | indeed | 0 | 0 | $0.0010 |
| 0417_indeed_bhubaneswar_home_tutor.json | eGpYJDSDHkBovnQ8t | bhubaneswar | indeed | 0 | 0 | $0.0010 |
| 0418_naukri_bhubaneswar_electrician.json | 3ytUqWrifA8Xll4i5 | bhubaneswar | naukri | 2 | 2 | $0.0018 |
| 0419_naukri_bhubaneswar_fitter.json | 1hdFrUlZKq4stsDYi | bhubaneswar | naukri | 2 | 2 | $0.0018 |
| 0420_naukri_bhubaneswar_data_entry_operator.json | x5vTz43GYhDSBwjmn | bhubaneswar | naukri | 24 | 24 | $0.0106 |
| 0421_naukri_bhubaneswar_telecaller.json | K87WOtOpavrkAKMG5 | bhubaneswar | naukri | 25 | 25 | $0.0110 |
| 0422_naukri_bhubaneswar_accounts_assistant.json | PRKlS9GI6TaRYhncb | bhubaneswar | naukri | 5 | 5 | $0.0030 |
| 0423_naukri_bhubaneswar_home_tutor.json | 6rjt0L1pt7NDOEnTB | bhubaneswar | naukri | 24 | 24 | $0.0106 |
| 0424_indeed_varanasi_electrician.json | Rc6cbISpO21zj81Ne | varanasi | indeed | 1 | 1 | $0.0011 |
| 0425_indeed_varanasi_fitter.json | eGdtrM8eNF4CjCW00 | varanasi | indeed | 0 | 0 | $0.0010 |
| 0426_indeed_varanasi_data_entry_operator.json | to0PIcICkEgU2vhNa | varanasi | indeed | 2 | 2 | $0.0012 |
| 0427_indeed_varanasi_telecaller.json | QMzVTb9SI3QAVkCb8 | varanasi | indeed | 13 | 13 | $0.0023 |
| 0428_indeed_varanasi_accounts_assistant.json | O9h0x3ACTlNClC9e0 | varanasi | indeed | 0 | 0 | $0.0010 |
| 0429_indeed_varanasi_home_tutor.json | OkBRDa0btz5M9Ar9T | varanasi | indeed | 0 | 0 | $0.0010 |
| 0430_naukri_varanasi_electrician.json | HyCKgjDrGzVf0mKzJ | varanasi | naukri | 2 | 2 | $0.0018 |
| 0431_naukri_varanasi_fitter.json | Bi0d5PA3IUjIevaWy | varanasi | naukri | 5 | 5 | $0.0030 |
| 0432_naukri_varanasi_data_entry_operator.json | lXeQyNuPaBUB4emrH | varanasi | naukri | 3 | 3 | $0.0022 |
| 0433_naukri_varanasi_telecaller.json | gxnsFcTIMeYz5QHh3 | varanasi | naukri | 11 | 11 | $0.0054 |
| 0434_naukri_varanasi_accounts_assistant.json | JKKTneRyYg8UdynLt | varanasi | naukri | 3 | 3 | $0.0022 |
| 0435_naukri_varanasi_home_tutor.json | dmBVQAEoS7ggQ6K1n | varanasi | naukri | 5 | 5 | $0.0030 |
| 0436_indeed_ranchi_electrician.json | SzV0o9LseTgArLXg5 | ranchi | indeed | 0 | 0 | $0.0010 |
| 0437_indeed_ranchi_fitter.json | RO24bDpNEBFlPHm80 | ranchi | indeed | 1 | 1 | $0.0011 |
| 0438_indeed_ranchi_data_entry_operator.json | 09GgySasL2C4VFtRd | ranchi | indeed | 0 | 0 | $0.0010 |
| 0439_indeed_ranchi_telecaller.json | xgrapZn7gNsNSMwaV | ranchi | indeed | 5 | 5 | $0.0015 |
| 0440_indeed_ranchi_accounts_assistant.json | 5wRWjuG1mqNXUbw0K | ranchi | indeed | 0 | 0 | $0.0010 |
| 0441_indeed_ranchi_home_tutor.json | DFe9IKjoPabxWJuSf | ranchi | indeed | 0 | 0 | $0.0010 |
| 0442_naukri_ranchi_electrician.json | 9y5CPKgIdrl8BAysa | ranchi | naukri | 1 | 1 | $0.0014 |
| 0443_naukri_ranchi_fitter.json | BWwRhY7942F3yofmt | ranchi | naukri | 3 | 3 | $0.0022 |
| 0444_naukri_ranchi_data_entry_operator.json | FYbSfvBaD5Vfdh5QL | ranchi | naukri | 8 | 8 | $0.0042 |
| 0445_naukri_ranchi_telecaller.json | Ar0epLu88ovzVfyDn | ranchi | naukri | 25 | 25 | $0.0110 |
| 0446_naukri_ranchi_accounts_assistant.json | 01vjzVHUfDgXeC9NS | ranchi | naukri | 4 | 4 | $0.0026 |
| 0447_naukri_ranchi_home_tutor.json | Cj3X35K99KcAyn1rr | ranchi | naukri | 8 | 8 | $0.0042 |
| 0448_indeed_guwahati_electrician.json | FMKdWrdxLCP3gvWzk | guwahati | indeed | 3 | 3 | $0.0013 |
| 0449_indeed_guwahati_fitter.json | yxCS4S8bZTuoUQz6m | guwahati | indeed | 2 | 2 | $0.0012 |
| 0450_indeed_guwahati_data_entry_operator.json | qZKTbvyq7dSqZjr7I | guwahati | indeed | 4 | 4 | $0.0014 |
| 0451_indeed_guwahati_telecaller.json | iLz4Q5VfOK96JRN3D | guwahati | indeed | 6 | 6 | $0.0016 |
| 0452_indeed_guwahati_accounts_assistant.json | T6qalmYWRIzCl9rxT | guwahati | indeed | 2 | 2 | $0.0012 |
| 0453_indeed_guwahati_home_tutor.json | jB5fOemLYCanXlyoQ | guwahati | indeed | 2 | 2 | $0.0012 |
| 0454_naukri_guwahati_electrician.json | VLrYMmwyKjYuqNE34 | guwahati | naukri | 25 | 25 | $0.0110 |
| 0455_naukri_guwahati_fitter.json | rKVqKTq8dPCMhtcwZ | guwahati | naukri | 25 | 25 | $0.0110 |
| 0456_naukri_guwahati_data_entry_operator.json | BOTXFaI6HydiJonUN | guwahati | naukri | 2 | 2 | $0.0018 |
| 0457_naukri_guwahati_telecaller.json | C09NFIwyZvsYSkYe8 | guwahati | naukri | 20 | 19 | $0.0090 |
| 0458_naukri_guwahati_accounts_assistant.json | TeCbbKIEuvNOVyekO | guwahati | naukri | 3 | 3 | $0.0022 |
| 0459_naukri_guwahati_home_tutor.json | vtlwh9nLamfII4I0E | guwahati | naukri | 8 | 8 | $0.0042 |
| 0460_indeed_agra_electrician.json | Cd3rThCNiDj36mgTe | agra | indeed | 1 | 1 | $0.0011 |
| 0461_indeed_agra_fitter.json | EbOBu5z7zfHHPd9ee | agra | indeed | 0 | 0 | $0.0010 |
| 0462_indeed_agra_data_entry_operator.json | fmG4zFAhRUYdNz9nq | agra | indeed | 8 | 8 | $0.0018 |
| 0463_indeed_agra_telecaller.json | gYBomrjWfizA3iGob | agra | indeed | 5 | 5 | $0.0015 |
| 0464_indeed_agra_accounts_assistant.json | tZ3blpGlIkniqdKsi | agra | indeed | 2 | 2 | $0.0012 |
| 0465_indeed_agra_home_tutor.json | GZLDdrHsGg8dzFx5e | agra | indeed | 0 | 0 | $0.0010 |
| 0466_naukri_agra_electrician.json | KrfUf0WmYTi5NB5y9 | agra | naukri | 1 | 1 | $0.0014 |
| 0467_naukri_agra_fitter.json | hQLOF1nylbVQ7D3mg | agra | naukri | 3 | 3 | $0.0022 |
| 0468_naukri_agra_data_entry_operator.json | 8c4J9pTeHH8nAIox6 | agra | naukri | 3 | 3 | $0.0022 |
| 0469_naukri_agra_telecaller.json | Q4lRXjdX1PG5SPtjJ | agra | naukri | 19 | 18 | $0.0086 |
| 0470_naukri_agra_accounts_assistant.json | qrY9qqm76LrpESGIf | agra | naukri | 1 | 1 | $0.0014 |
| 0471_naukri_agra_home_tutor.json | CasZIAdtcnbp2n4Ex | agra | naukri | 10 | 9 | $0.0050 |

Worker D estimated spend: **$0.234**.

## Deeper collection, worker E (2026-10-02)

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0500_naukri_hyderabad_electrician.json | bmYIJJhbPlIDMArCv | hyderabad | naukri | 12 | 12 | $0.0058 |
| 0501_naukri_hyderabad_fitter.json | LC8H5TCKRDH0eQNg2 | hyderabad | naukri | 6 | 6 | $0.0034 |
| 0502_naukri_hyderabad_data_entry_operator.json | 1cz5HDV9NOktyvLtw | hyderabad | naukri | 50 | 46 | $0.0210 |
| 0503_naukri_hyderabad_telecaller.json | mK6S3Jjesg3XPDskM | hyderabad | naukri | 50 | 50 | $0.0210 |
| 0504_naukri_hyderabad_accounts_assistant.json | qv2okbLSgU2qWwKKr | hyderabad | naukri | 42 | 42 | $0.0178 |
| 0505_naukri_hyderabad_home_tutor.json | NWRZaWYNFGItv1DsH | hyderabad | naukri | 50 | 50 | $0.0210 |
| 0506_indeed_surat_electrician.json | O5kPlYQ7csMd18LGH | surat | indeed | 5 | 5 | $0.0015 |
| 0507_indeed_surat_fitter.json | lHgNnXlQoQVHct8ym | surat | indeed | 6 | 6 | $0.0016 |
| 0508_indeed_surat_data_entry_operator.json | f7wpdXSGTZkYaJCqV | surat | indeed | 20 | 20 | $0.0030 |
| 0509_indeed_surat_telecaller.json | fUsWRoWZJ3kcKiL2Q | surat | indeed | 18 | 18 | $0.0028 |
| 0510_indeed_surat_accounts_assistant.json | UD8A892LGvSP164XV | surat | indeed | 7 | 7 | $0.0017 |
| 0511_indeed_surat_home_tutor.json | WZ6RGeUBzxkFUZtzs | surat | indeed | 10 | 10 | $0.0020 |
| 0512_naukri_surat_electrician.json | bVrMusUTz7gomAh4x | surat | naukri | 5 | 5 | $0.0030 |
| 0513_naukri_surat_fitter.json | zG3fu8MMq8BV6onMU | surat | naukri | 7 | 7 | $0.0038 |
| 0514_naukri_surat_data_entry_operator.json | hctCS4dggDDBgq35d | surat | naukri | 24 | 24 | $0.0106 |
| 0515_naukri_surat_telecaller.json | ctj2LqqS5KFNBaGe5 | surat | naukri | 25 | 23 | $0.0110 |
| 0516_naukri_surat_accounts_assistant.json | c0hXx5xVNFJUk1GyZ | surat | naukri | 6 | 6 | $0.0034 |
| 0517_naukri_surat_home_tutor.json | nUrPYg2QvvajQnf6w | surat | naukri | 25 | 25 | $0.0110 |

Worker E estimated spend: **$0.145**.


## Refresh 2026-10-26 (plan `refresh_2026-10-26.plan.json`)

Same method and fields as the sections above: every run started through the Apify MCP tools with
`memory: 256`, `maxTotalChargeUsd: 0.03` and `waitSecs: 0`, read back with `get-dataset-items`
asking only for the converter's fields, and written by `tools/apify_to_seed.py`. Employers that are
plainly a private person's name were dropped by hand (`--drop`), counted in `items_dropped_pii`.

| city | board | runs | items fetched | items kept in file | newest post |
|---|---|---|---|---|---|
| agra | indeed | 6 | 4 | 4 | 2026-11-15 |
| agra | naukri | 6 | 117 | 115 | 2026-11-17 |
| ahmedabad | indeed | 6 | 116 | 115 | 2026-10-26 |
| ahmedabad | naukri | 6 | 146 | 145 | 2026-10-26 |
| bengaluru | indeed | 6 | 115 | 115 | 2026-10-26 |
| bengaluru | naukri | 6 | 242 | 238 | 2026-10-26 |
| bhopal | indeed | 6 | 24 | 24 | 2026-10-26 |
| bhopal | naukri | 6 | 133 | 131 | 2026-10-27 |
| bhubaneswar | indeed | 6 | 25 | 25 | 2026-10-26 |
| bhubaneswar | naukri | 6 | 133 | 132 | 2026-10-26 |
| chennai | indeed | 6 | 143 | 143 | 2026-10-26 |
| chennai | naukri | 6 | 138 | 136 | 2026-10-26 |
| delhi | indeed | 6 | 124 | 124 | 2026-10-26 |
| delhi | naukri | 6 | 222 | 216 | 2026-10-26 |
| guwahati | indeed | 6 | 12 | 12 | 2026-10-26 |
| guwahati | naukri | 6 | 54 | 54 | 2026-10-23 |
| hyderabad | indeed | 6 | 67 | 67 | 2026-10-26 |
| hyderabad | naukri | 6 | 204 | 198 | 2026-10-27 |
| indore | indeed | 6 | 33 | 33 | 2026-10-26 |
| indore | naukri | 6 | 151 | 150 | 2026-10-26 |
| jaipur | indeed | 6 | 55 | 55 | 2026-10-26 |
| jaipur | naukri | 6 | 172 | 169 | 2026-10-26 |
| kanpur | indeed | 6 | 32 | 32 | 2026-10-26 |
| kanpur | naukri | 6 | 35 | 30 | 2026-10-26 |
| kolkata | indeed | 6 | 75 | 75 | 2026-10-26 |
| kolkata | naukri | 6 | 94 | 94 | 2026-10-26 |
| lucknow | indeed | 6 | 35 | 35 | 2026-10-26 |
| lucknow | naukri | 6 | 259 | 256 | 2026-10-26 |
| mumbai | indeed | 6 | 255 | 254 | 2026-10-26 |
| mumbai | naukri | 6 | 239 | 233 | 2026-10-26 |
| nagpur | indeed | 6 | 29 | 29 | 2026-10-26 |
| nagpur | naukri | 6 | 69 | 68 | 2026-10-26 |
| patna | indeed | 6 | 25 | 25 | 2026-10-26 |
| patna | naukri | 6 | 43 | 43 | 2026-10-26 |
| pune | indeed | 6 | 108 | 108 | 2026-10-26 |
| pune | naukri | 6 | 236 | 235 | 2026-10-26 |
| ranchi | indeed | 6 | 7 | 7 | 2026-10-24 |
| ranchi | naukri | 6 | 70 | 66 | 2026-10-26 |
| surat | indeed | 6 | 72 | 70 | 2026-10-26 |
| surat | naukri | 6 | 88 | 87 | 2026-10-26 |
| varanasi | indeed | 6 | 4 | 4 | 2026-10-23 |
| varanasi | naukri | 6 | 51 | 51 | 2026-10-24 |

| file | run | city | board | items fetched | kept | est. cost |
|---|---|---|---|---|---|---|
| 0601_indeed_jaipur_electrician.json | Bg3lMtUDf2ufKFwm2 | jaipur | indeed | 5 | 5 | $0.0015 |
| 0602_indeed_jaipur_fitter.json | L5QxKjo5uGxuOaOWn | jaipur | indeed | 2 | 2 | $0.0012 |
| 0603_indeed_jaipur_telecaller.json | L2djLMa6redaCeOxR | jaipur | indeed | 14 | 14 | $0.0024 |
| 0604_indeed_jaipur_home_tutor.json | vBfkOXkTPUy2hLgef | jaipur | indeed | 11 | 11 | $0.0021 |
| 0605_naukri_jaipur_fitter.json | vg6T7I2edh4KYk1bo | jaipur | naukri | 1 | 1 | $0.0014 |
| 0606_naukri_jaipur_accounts_assistant.json | FQ0SEC7M20RbsxRi9 | jaipur | naukri | 19 | 18 | $0.0086 |
| 0607_indeed_jaipur_data_entry_operator.json | SFNSfzJCCBdfcOU1T | jaipur | indeed | 19 | 19 | $0.0029 |
| 0608_indeed_jaipur_accounts_assistant.json | GhzWHzpYgc47QLjWz | jaipur | indeed | 4 | 4 | $0.0014 |
| 0609_naukri_jaipur_electrician.json | jRAVDlYfVedsbxXrE | jaipur | naukri | 2 | 2 | $0.0018 |
| 0610_naukri_jaipur_data_entry_operator.json | h8GeQ703kPtqpzurc | jaipur | naukri | 50 | 50 | $0.0210 |
| 0611_naukri_jaipur_home_tutor.json | ydj5T3u6KpmS4GFSs | jaipur | naukri | 50 | 49 | $0.0210 |
| 0612_naukri_jaipur_telecaller.json | dz5KyarCLHA4r0FjF | jaipur | naukri | 50 | 49 | $0.0210 |
| 0613_indeed_lucknow_electrician.json | z6G8UjZbN9gf8eHMT | lucknow | indeed | 2 | 2 | $0.0012 |
| 0614_indeed_lucknow_fitter.json | D4KSINgyJwtxQt5o4 | lucknow | indeed | 0 | 0 | $0.0010 |
| 0615_indeed_lucknow_telecaller.json | 2wasDxgPaA4rMhDpm | lucknow | indeed | 17 | 17 | $0.0027 |
| 0616_indeed_lucknow_home_tutor.json | HHsDy2arshPdK6D3C | lucknow | indeed | 3 | 3 | $0.0013 |
| 0617_naukri_lucknow_fitter.json | yeYmtj7P1AkaTmv8d | lucknow | naukri | 50 | 50 | $0.0210 |
| 0618_naukri_lucknow_accounts_assistant.json | XC0KBOefpYNg2km6Z | lucknow | naukri | 9 | 9 | $0.0046 |
| 0619_indeed_lucknow_data_entry_operator.json | hElUGOM8ceSkzibDJ | lucknow | indeed | 8 | 8 | $0.0018 |
| 0620_indeed_lucknow_accounts_assistant.json | 7lrYdjlII7tqHKWzr | lucknow | indeed | 5 | 5 | $0.0015 |
| 0621_naukri_lucknow_electrician.json | eaVzG7axti4YLw2uY | lucknow | naukri | 50 | 48 | $0.0210 |
| 0622_naukri_lucknow_data_entry_operator.json | lxeNJQ8WqS6dVkaSV | lucknow | naukri | 50 | 50 | $0.0210 |
| 0623_naukri_lucknow_home_tutor.json | QKNPsPhwvj0bY5G9v | lucknow | naukri | 50 | 49 | $0.0210 |
| 0624_naukri_lucknow_telecaller.json | zaIVa8yJXzEV9R519 | lucknow | naukri | 50 | 50 | $0.0210 |
| 0625_indeed_delhi_electrician.json | Uyyq1t0r3kkEv29d6 | delhi | indeed | 10 | 10 | $0.0020 |
| 0626_indeed_delhi_fitter.json | nKvkacsQiSeZEkGkw | delhi | indeed | 7 | 7 | $0.0017 |
| 0627_indeed_delhi_telecaller.json | 37RIkvczX4gPnqmP8 | delhi | indeed | 35 | 35 | $0.0045 |
| 0628_indeed_delhi_home_tutor.json | dH3usbvHzjV0Ra34m | delhi | indeed | 39 | 39 | $0.0049 |
| 0629_naukri_delhi_fitter.json | WuXgFnghSg8J4zvXe | delhi | naukri | 10 | 10 | $0.0050 |
| 0630_naukri_delhi_accounts_assistant.json | bd7HQ5NYRqM6U4Kyo | delhi | naukri | 50 | 50 | $0.0210 |
| 0631_indeed_delhi_data_entry_operator.json | dIww3Mai5XGMy2WxW | delhi | indeed | 16 | 16 | $0.0026 |
| 0632_indeed_delhi_accounts_assistant.json | dSY7EyylRwme3z7oB | delhi | indeed | 17 | 17 | $0.0027 |
| 0633_naukri_delhi_electrician.json | lbpscx1lDioycDtQ4 | delhi | naukri | 12 | 12 | $0.0058 |
| 0634_naukri_delhi_data_entry_operator.json | VoYL51eIECPLfvwdG | delhi | naukri | 50 | 48 | $0.0210 |
| 0635_naukri_delhi_home_tutor.json | NtvOv4g0hLgYIPGyd | delhi | naukri | 50 | 47 | $0.0210 |
| 0636_naukri_delhi_telecaller.json | ConNMgZyR45ewcvoT | delhi | naukri | 50 | 49 | $0.0210 |
| 0637_indeed_mumbai_electrician.json | wVpF8aWt1XvVH61hf | mumbai | indeed | 22 | 22 | $0.0032 |
| 0638_indeed_mumbai_fitter.json | FdX98P2G67kIQsJoa | mumbai | indeed | 29 | 29 | $0.0039 |
| 0639_indeed_mumbai_data_entry_operator.json | aVKZIDDLAGBryup1v | mumbai | indeed | 71 | 70 | $0.0081 |
| 0640_indeed_mumbai_telecaller.json | Wfchy61omhvCmAdWj | mumbai | indeed | 50 | 50 | $0.0060 |
| 0641_indeed_mumbai_home_tutor.json | L4UxeHcLLNtUdzBAA | mumbai | indeed | 42 | 42 | $0.0052 |
| 0642_naukri_mumbai_electrician.json | 8hcuk4UPxIvbr9aKR | mumbai | naukri | 21 | 21 | $0.0094 |
| 0643_indeed_mumbai_accounts_assistant.json | 94IuffwFk6QPW225c | mumbai | indeed | 41 | 41 | $0.0051 |
| 0644_naukri_mumbai_fitter.json | d9DPlabq4VcnlSKzv | mumbai | naukri | 18 | 18 | $0.0082 |
| 0645_naukri_mumbai_data_entry_operator.json | ZC5hFvGp8CVNhmozH | mumbai | naukri | 50 | 48 | $0.0210 |
| 0646_naukri_mumbai_telecaller.json | 6YL83Lbb4Fj1ljVoZ | mumbai | naukri | 50 | 49 | $0.0210 |
| 0647_naukri_mumbai_accounts_assistant.json | Xb6eKkcRvAHND0p1s | mumbai | naukri | 50 | 49 | $0.0210 |
| 0648_naukri_mumbai_home_tutor.json | d93eZ864CFgii1jWQ | mumbai | naukri | 50 | 48 | $0.0210 |
| 0649_indeed_bengaluru_electrician.json | GrRrTiQTsq8bhfzQv | bengaluru | indeed | 14 | 14 | $0.0024 |
| 0650_indeed_bengaluru_fitter.json | dH7u1Ri8uGIQ294QE | bengaluru | indeed | 10 | 10 | $0.0020 |
| 0651_indeed_bengaluru_data_entry_operator.json | O8lL3RFXlUOnLYead | bengaluru | indeed | 17 | 17 | $0.0027 |
| 0652_indeed_bengaluru_telecaller.json | NCNNfC4pQCiawxy7x | bengaluru | indeed | 47 | 47 | $0.0057 |
| 0653_indeed_bengaluru_accounts_assistant.json | xgAl8j8gcgB0cSEdg | bengaluru | indeed | 18 | 18 | $0.0028 |
| 0654_indeed_bengaluru_home_tutor.json | hucBulGAqHgdvt4lB | bengaluru | indeed | 9 | 9 | $0.0019 |
| 0655_naukri_bengaluru_electrician.json | sdL0wbEfD6jjJ9zGT | bengaluru | naukri | 22 | 21 | $0.0098 |
| 0656_naukri_bengaluru_fitter.json | zJqbnsXYrbP5b19TU | bengaluru | naukri | 20 | 19 | $0.0090 |
| 0657_naukri_bengaluru_telecaller.json | rXUUbJt728t3JYHXF | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0658_naukri_bengaluru_data_entry_operator.json | DnMsaZfS0kfeY0pNH | bengaluru | naukri | 50 | 48 | $0.0210 |
| 0659_naukri_bengaluru_accounts_assistant.json | A2EmDE4wtgg8kLmhD | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0660_naukri_bengaluru_home_tutor.json | 92tGZHv85EXE36Ycd | bengaluru | naukri | 50 | 50 | $0.0210 |
| 0661_indeed_hyderabad_electrician.json | 1HF9NIOzqFQ3QjVOd | hyderabad | indeed | 4 | 4 | $0.0014 |
| 0662_indeed_hyderabad_fitter.json | ekb2E056Lf7TjcxfC | hyderabad | indeed | 6 | 6 | $0.0016 |
| 0663_indeed_hyderabad_data_entry_operator.json | OFuhSOeBkecSnJ7ao | hyderabad | indeed | 10 | 10 | $0.0020 |
| 0664_indeed_hyderabad_telecaller.json | zut2yr6eDhEFzuzq8 | hyderabad | indeed | 37 | 37 | $0.0047 |
| 0665_indeed_hyderabad_accounts_assistant.json | QOw2QbY1lwP7cEaVm | hyderabad | indeed | 7 | 7 | $0.0017 |
| 0666_indeed_hyderabad_home_tutor.json | dh6QiNUAuOQDIFPvB | hyderabad | indeed | 3 | 3 | $0.0013 |
| 0667_naukri_hyderabad_electrician.json | tzaH87RXVh9JDFdiy | hyderabad | naukri | 13 | 13 | $0.0062 |
| 0668_naukri_hyderabad_fitter.json | ghxkDUoiNdNIpHOjl | hyderabad | naukri | 6 | 6 | $0.0034 |
| 0669_naukri_hyderabad_data_entry_operator.json | RblDr7ORqlwuqUQ5R | hyderabad | naukri | 50 | 46 | $0.0210 |
| 0670_naukri_hyderabad_telecaller.json | 4L4nkO84Vke6gQRd9 | hyderabad | naukri | 50 | 49 | $0.0210 |
| 0671_naukri_hyderabad_accounts_assistant.json | FBK0fHlbRTN3IRdjW | hyderabad | naukri | 35 | 34 | $0.0150 |
| 0672_naukri_hyderabad_home_tutor.json | V96WW7ULIa9zWHcZm | hyderabad | naukri | 50 | 50 | $0.0210 |
| 0673_naukri_pune_electrician.json | H7K41x5Prh5RbWhtd | pune | naukri | 24 | 24 | $0.0106 |
| 0674_naukri_pune_fitter.json | LC5rhiP0JcGCn454v | pune | naukri | 30 | 30 | $0.0130 |
| 0675_naukri_pune_data_entry_operator.json | O8XMKXw8dcsDPriwX | pune | naukri | 45 | 45 | $0.0190 |
| 0676_naukri_pune_telecaller.json | RyB5S7M42NNtOeDjf | pune | naukri | 30 | 30 | $0.0130 |
| 0677_naukri_pune_accounts_assistant.json | UNWWJyf0LZxj3RIgg | pune | naukri | 35 | 34 | $0.0150 |
| 0678_naukri_pune_home_tutor.json | IxIBcVr72fNjDrYns | pune | naukri | 72 | 72 | $0.0298 |
| 0679_indeed_pune_electrician.json | Pynz3VLmVgfcJcjhP | pune | indeed | 10 | 10 | $0.0020 |
| 0680_indeed_pune_fitter.json | AsOMEHU5ksUtMNmVG | pune | indeed | 12 | 12 | $0.0022 |
| 0681_indeed_pune_data_entry_operator.json | 8JQbl1HpWAxh68OEB | pune | indeed | 43 | 43 | $0.0053 |
| 0682_indeed_pune_telecaller.json | MuzwIPzIUFIjP6pma | pune | indeed | 26 | 26 | $0.0036 |
| 0683_indeed_pune_accounts_assistant.json | oFUx7j0VGsT5iAPdz | pune | indeed | 8 | 8 | $0.0018 |
| 0684_indeed_pune_home_tutor.json | gPDYSr3a9waz1imkB | pune | indeed | 9 | 9 | $0.0019 |
| 0685_indeed_ahmedabad_electrician.json | zk2HxIaVUq1I171LM | ahmedabad | indeed | 20 | 19 | $0.0030 |
| 0686_indeed_ahmedabad_fitter.json | uyfin0Z32ubOaooKG | ahmedabad | indeed | 24 | 24 | $0.0034 |
| 0687_indeed_ahmedabad_data_entry_operator.json | RXpZkcpNfN1BQvNaF | ahmedabad | indeed | 30 | 30 | $0.0040 |
| 0688_indeed_ahmedabad_telecaller.json | QglaUCbcMvhQoRgot | ahmedabad | indeed | 20 | 20 | $0.0030 |
| 0689_indeed_ahmedabad_home_tutor.json | OVYLN51bk8fXq3nHd | ahmedabad | indeed | 14 | 14 | $0.0024 |
| 0690_naukri_ahmedabad_electrician.json | hUSPFhjSvcS56vw98 | ahmedabad | naukri | 7 | 7 | $0.0038 |
| 0691_naukri_ahmedabad_fitter.json | tnG5IOnbayC5ZV5as | ahmedabad | naukri | 9 | 9 | $0.0046 |
| 0692_naukri_ahmedabad_data_entry_operator.json | LYkQb0Z6llgxJkqZQ | ahmedabad | naukri | 30 | 30 | $0.0130 |
| 0693_naukri_ahmedabad_telecaller.json | IobbzYfVa1JXo4J3W | ahmedabad | naukri | 20 | 20 | $0.0090 |
| 0694_naukri_ahmedabad_accounts_assistant.json | RvDGAfuGqwlQheum9 | ahmedabad | naukri | 30 | 29 | $0.0130 |
| 0695_naukri_ahmedabad_home_tutor.json | G0jvMs7gbNh1Zqrw0 | ahmedabad | naukri | 50 | 50 | $0.0210 |
| 0696_indeed_ahmedabad_accounts_assistant.json | IdGB6YnUf57eTnQfl | ahmedabad | indeed | 8 | 8 | $0.0018 |
| 0697_indeed_kolkata_electrician.json | k7paFASgX8805P6eJ | kolkata | indeed | 7 | 7 | $0.0017 |
| 0698_indeed_kolkata_fitter.json | lqsDPw2L7jtD2lPqq | kolkata | indeed | 5 | 5 | $0.0015 |
| 0699_indeed_kolkata_data_entry_operator.json | 83acgaVWmbvcfZBmd | kolkata | indeed | 30 | 30 | $0.0040 |
| 0700_indeed_kolkata_telecaller.json | MVYfdlz7TMNFge8nf | kolkata | indeed | 19 | 19 | $0.0029 |
| 0701_indeed_kolkata_accounts_assistant.json | 76K1C0YtzqNofDWDb | kolkata | indeed | 9 | 9 | $0.0019 |
| 0702_indeed_kolkata_home_tutor.json | 8XUsbiQo0yIs5Kp8G | kolkata | indeed | 5 | 5 | $0.0015 |
| 0703_naukri_kolkata_electrician.json | RLdqUVwC9aYXWeeZs | kolkata | naukri | 5 | 5 | $0.0030 |
| 0704_naukri_kolkata_fitter.json | IY62x9Ql3f0e5skMA | kolkata | naukri | 4 | 4 | $0.0026 |
| 0705_naukri_kolkata_data_entry_operator.json | eKe1BWAJYLNfmajiK | kolkata | naukri | 25 | 25 | $0.0110 |
| 0706_naukri_kolkata_telecaller.json | y7oV1wCHaHhYDoclD | kolkata | naukri | 20 | 20 | $0.0090 |
| 0707_naukri_kolkata_accounts_assistant.json | pCBEmfReiBW65DS0Y | kolkata | naukri | 15 | 15 | $0.0070 |
| 0708_naukri_kolkata_home_tutor.json | SKG7Sdm3nPhobRIMW | kolkata | naukri | 25 | 25 | $0.0110 |
| 0709_indeed_chennai_electrician.json | 8aePiRYENqGBunfaz | chennai | indeed | 16 | 16 | $0.0026 |
| 0710_indeed_chennai_fitter.json | PnJuoXprr4B8o22VX | chennai | indeed | 29 | 29 | $0.0039 |
| 0711_indeed_chennai_data_entry_operator.json | YANT9Hnruergs6dgv | chennai | indeed | 30 | 30 | $0.0040 |
| 0712_indeed_chennai_telecaller.json | gZoH2abhecVrRMz80 | chennai | indeed | 20 | 20 | $0.0030 |
| 0713_indeed_chennai_accounts_assistant.json | kbkRdpb1G8MvzRqTT | chennai | indeed | 29 | 29 | $0.0039 |
| 0714_indeed_chennai_home_tutor.json | ag1UWtxvV0hTBZdfX | chennai | indeed | 19 | 19 | $0.0029 |
| 0715_naukri_chennai_electrician.json | 3PQwwHJDUlr7h1wsH | chennai | naukri | 29 | 28 | $0.0126 |
| 0716_naukri_chennai_fitter.json | 3HbjsgikPj99jKzrl | chennai | naukri | 24 | 24 | $0.0106 |
| 0717_naukri_chennai_data_entry_operator.json | CCf9f6oKVnqMMiuFq | chennai | naukri | 25 | 25 | $0.0110 |
| 0718_naukri_chennai_telecaller.json | XLuaAForuHluhgG6k | chennai | naukri | 20 | 19 | $0.0090 |
| 0719_naukri_chennai_home_tutor.json | TbNtbdrr5NpVBssSt | chennai | naukri | 15 | 15 | $0.0070 |
| 0720_naukri_chennai_accounts_assistant.json | 7MzIyqDrZ8rOJrbHV | chennai | naukri | 25 | 25 | $0.0110 |
| 0721_indeed_indore_electrician.json | rg4ElkvXrk6nJRZ6s | indore | indeed | 0 | 0 | $0.0010 |
| 0722_indeed_indore_fitter.json | hHeT0x1MuUB1c6Cl9 | indore | indeed | 2 | 2 | $0.0012 |
| 0723_indeed_indore_data_entry_operator.json | z8DZqMD4aY62DffXE | indore | indeed | 11 | 11 | $0.0021 |
| 0724_indeed_indore_telecaller.json | MqpiDfpbABYxfugU9 | indore | indeed | 8 | 8 | $0.0018 |
| 0725_indeed_indore_accounts_assistant.json | Mj5alkoLp3tnQWu40 | indore | indeed | 7 | 7 | $0.0017 |
| 0726_indeed_indore_home_tutor.json | tJpexJ1SvPkaa1hen | indore | indeed | 5 | 5 | $0.0015 |
| 0727_naukri_indore_electrician.json | J60cju6XqFLxdulaH | indore | naukri | 2 | 2 | $0.0018 |
| 0728_naukri_indore_fitter.json | J8Z2gNcKbfexSnBd1 | indore | naukri | 4 | 4 | $0.0026 |
| 0729_naukri_indore_data_entry_operator.json | 5ob2RqlwSldYM5sSa | indore | naukri | 50 | 49 | $0.0210 |
| 0730_naukri_indore_telecaller.json | x0ZRGKjejYlQU9u57 | indore | naukri | 50 | 50 | $0.0210 |
| 0731_naukri_indore_accounts_assistant.json | dld9ngM5uE0VrTTcN | indore | naukri | 4 | 4 | $0.0026 |
| 0732_naukri_indore_home_tutor.json | qa6Ppt77GeXRfrg74 | indore | naukri | 41 | 41 | $0.0174 |
| 0733_indeed_bhopal_electrician.json | dcFjbZOrG95f2JYdE | bhopal | indeed | 2 | 2 | $0.0012 |
| 0734_indeed_bhopal_fitter.json | MtbLnykovebqzdrKI | bhopal | indeed | 1 | 1 | $0.0011 |
| 0735_indeed_bhopal_telecaller.json | rp9UIAsPorUV1n5II | bhopal | indeed | 7 | 7 | $0.0017 |
| 0736_indeed_bhopal_accounts_assistant.json | jDe4DNfWsqmnXCYl2 | bhopal | indeed | 5 | 5 | $0.0015 |
| 0737_indeed_bhopal_home_tutor.json | SIe2P1U65ohzicDGn | bhopal | indeed | 2 | 2 | $0.0012 |
| 0738_indeed_bhopal_data_entry_operator.json | r2g7Vq3o6Qe0vJmgO | bhopal | indeed | 7 | 7 | $0.0017 |
| 0739_naukri_bhopal_electrician.json | fdQQv2IcoRFDXg5AA | bhopal | naukri | 2 | 2 | $0.0018 |
| 0740_naukri_bhopal_fitter.json | asuC4f2pAatTvVVJF | bhopal | naukri | 2 | 2 | $0.0018 |
| 0741_naukri_bhopal_data_entry_operator.json | jbr8nRqecRBrf4scM | bhopal | naukri | 21 | 21 | $0.0094 |
| 0742_naukri_bhopal_telecaller.json | 5MqALsLds85Pzkbbe | bhopal | naukri | 44 | 44 | $0.0186 |
| 0743_naukri_bhopal_accounts_assistant.json | Vf4Lqi2ad6xca6nnC | bhopal | naukri | 50 | 48 | $0.0210 |
| 0744_naukri_bhopal_home_tutor.json | JQfXFBADNR9QZOd3b | bhopal | naukri | 14 | 14 | $0.0066 |
| 0745_indeed_patna_electrician.json | u638FavcDSZpN5AeI | patna | indeed | 1 | 1 | $0.0011 |
| 0746_indeed_patna_data_entry_operator.json | nQ8D0Do2vWf3b5oOJ | patna | indeed | 12 | 12 | $0.0022 |
| 0747_indeed_patna_accounts_assistant.json | ayAA9tJscMvbPTUZn | patna | indeed | 2 | 2 | $0.0012 |
| 0748_indeed_patna_home_tutor.json | gIIjP0WrpYhqbS9Rf | patna | indeed | 1 | 1 | $0.0011 |
| 0749_naukri_patna_electrician.json | VFzZGQjWFFTiklCyz | patna | naukri | 3 | 3 | $0.0022 |
| 0750_naukri_patna_accounts_assistant.json | Nimd9dtsPJ1ZnCI8P | patna | naukri | 2 | 2 | $0.0018 |
| 0751_naukri_patna_home_tutor.json | hdwC5gso4AvJ4ZVff | patna | naukri | 12 | 12 | $0.0058 |
| 0752_indeed_patna_fitter.json | 7A65Z72oqf1suYAs8 | patna | indeed | 0 | 0 | $0.0010 |
| 0753_indeed_patna_telecaller.json | Olbz81G9bT2mQSR1H | patna | indeed | 9 | 9 | $0.0019 |
| 0754_naukri_patna_fitter.json | GhGC0mKFcs5dq3bTH | patna | naukri | 3 | 3 | $0.0022 |
| 0755_naukri_patna_telecaller.json | BCKFiI5F5ONd2bY1j | patna | naukri | 17 | 17 | $0.0078 |
| 0756_naukri_patna_data_entry_operator.json | Gzi4oh7G0YiZUBgBm | patna | naukri | 6 | 6 | $0.0034 |
| 0757_indeed_kanpur_electrician.json | lMG25dH4AavQK964n | kanpur | indeed | 2 | 2 | $0.0012 |
| 0758_indeed_kanpur_fitter.json | Pd8TJTYkMiMHD1ijz | kanpur | indeed | 0 | 0 | $0.0010 |
| 0759_indeed_kanpur_data_entry_operator.json | fTHEHEbmoeHV3oLTx | kanpur | indeed | 9 | 9 | $0.0019 |
| 0760_indeed_kanpur_telecaller.json | guZzZc2BBoIMVaz5c | kanpur | indeed | 13 | 13 | $0.0023 |
| 0761_indeed_kanpur_accounts_assistant.json | PwXWWg85xWu4s7U4W | kanpur | indeed | 4 | 4 | $0.0014 |
| 0762_indeed_kanpur_home_tutor.json | h0VFyd3YDgY6xFK8R | kanpur | indeed | 4 | 4 | $0.0014 |
| 0763_naukri_kanpur_electrician.json | wnVlMFSaMWLEgY6Df | kanpur | naukri | 1 | 1 | $0.0014 |
| 0764_naukri_kanpur_fitter.json | MMGDj23d8kbMcOxzI | kanpur | naukri | 1 | 1 | $0.0014 |
| 0765_naukri_kanpur_data_entry_operator.json | aMxkp5YIYZiJGxLPu | kanpur | naukri | 3 | 3 | $0.0022 |
| 0766_naukri_kanpur_telecaller.json | D1rrzmGCNTbSF1ajM | kanpur | naukri | 21 | 19 | $0.0094 |
| 0767_naukri_kanpur_accounts_assistant.json | 7dg66yn8Ovq34Y45e | kanpur | naukri | 1 | 1 | $0.0014 |
| 0768_naukri_kanpur_home_tutor.json | uqFchets2kZ7I0Xd5 | kanpur | naukri | 8 | 5 | $0.0042 |
| 0769_indeed_nagpur_electrician.json | e3bWxwO5b3KqXfmEl | nagpur | indeed | 3 | 3 | $0.0013 |
| 0770_indeed_nagpur_data_entry_operator.json | mqheA8ch0464ol2kc | nagpur | indeed | 9 | 9 | $0.0019 |
| 0771_indeed_nagpur_home_tutor.json | T0FxlXFVDleVKQ6c6 | nagpur | indeed | 1 | 1 | $0.0011 |
| 0772_naukri_nagpur_fitter.json | 4jZEyMBJuO9GcQa92 | nagpur | naukri | 1 | 1 | $0.0014 |
| 0773_naukri_nagpur_data_entry_operator.json | kpxQS9s2Pf9P2MELG | nagpur | naukri | 25 | 25 | $0.0110 |
| 0774_naukri_nagpur_telecaller.json | vqiJen6i0Pthiox5g | nagpur | naukri | 20 | 19 | $0.0090 |
| 0775_naukri_nagpur_accounts_assistant.json | OO4jNmO9gtEr7IvkI | nagpur | naukri | 6 | 6 | $0.0034 |
| 0776_naukri_nagpur_home_tutor.json | AmGh5xFMTKfUUGFIi | nagpur | naukri | 15 | 15 | $0.0070 |
| 0777_indeed_nagpur_telecaller.json | B9VnLIhkUcGi3Dw8C | nagpur | indeed | 7 | 7 | $0.0017 |
| 0778_indeed_nagpur_accounts_assistant.json | IRYEuRwl3gN42I13V | nagpur | indeed | 5 | 5 | $0.0015 |
| 0779_naukri_nagpur_electrician.json | 6UpMPHfMT5TGIbl2c | nagpur | naukri | 2 | 2 | $0.0018 |
| 0780_indeed_nagpur_fitter.json | Rti6zfN2SCOGH86ap | nagpur | indeed | 4 | 4 | $0.0014 |
| 0781_indeed_surat_electrician.json | G4yYcVbuOcGrkSIeM | surat | indeed | 6 | 6 | $0.0016 |
| 0782_indeed_surat_fitter.json | RMbsszxjkH0719n0B | surat | indeed | 7 | 7 | $0.0017 |
| 0783_indeed_surat_data_entry_operator.json | eHrwCM6C6HFcxjt0v | surat | indeed | 28 | 27 | $0.0038 |
| 0784_indeed_surat_accounts_assistant.json | LhfsnyGnhVebxw5vM | surat | indeed | 10 | 10 | $0.0020 |
| 0785_indeed_surat_home_tutor.json | NSjgOuRdwbM7d4k1X | surat | indeed | 9 | 9 | $0.0019 |
| 0786_naukri_surat_electrician.json | rhgHIW1hL6GDVRITg | surat | naukri | 6 | 6 | $0.0034 |
| 0787_naukri_surat_data_entry_operator.json | TsO6o62Wys9BD6hyA | surat | naukri | 25 | 25 | $0.0110 |
| 0788_naukri_surat_telecaller.json | RIoSeikA2VOfheT2n | surat | naukri | 20 | 19 | $0.0090 |
| 0789_naukri_surat_accounts_assistant.json | JNn9a78DeRbEHB0Wq | surat | naukri | 3 | 3 | $0.0022 |
| 0790_indeed_surat_telecaller.json | BHY7gjbSiT5SzKwaw | surat | indeed | 12 | 11 | $0.0022 |
| 0791_naukri_surat_fitter.json | sQNYZNgQx1ZLKfixV | surat | naukri | 9 | 9 | $0.0046 |
| 0792_naukri_surat_home_tutor.json | 2KrZetom3xw65RoRq | surat | naukri | 25 | 25 | $0.0110 |
| 0793_indeed_varanasi_electrician.json | KShykaGWicdBYF3Da | varanasi | indeed | 0 | 0 | $0.0010 |
| 0794_indeed_varanasi_fitter.json | Wkv7d1nofnUsCgnym | varanasi | indeed | 0 | 0 | $0.0010 |
| 0795_indeed_varanasi_data_entry_operator.json | MD64PNQqbWh3Mvn8d | varanasi | indeed | 0 | 0 | $0.0010 |
| 0796_indeed_varanasi_telecaller.json | 54EN13F0dUBPNLahh | varanasi | indeed | 3 | 3 | $0.0013 |
| 0797_indeed_varanasi_accounts_assistant.json | kV6EF8NaAv6r29jnO | varanasi | indeed | 0 | 0 | $0.0010 |
| 0798_indeed_varanasi_home_tutor.json | egGTWnLbSIVGBMcFF | varanasi | indeed | 1 | 1 | $0.0011 |
| 0799_naukri_varanasi_electrician.json | bNdWAPH5N7hNfBtMF | varanasi | naukri | 2 | 2 | $0.0018 |
| 0800_naukri_varanasi_fitter.json | t1OTkf8GHzXpSS834 | varanasi | naukri | 2 | 2 | $0.0018 |
| 0801_naukri_varanasi_data_entry_operator.json | iqauZ8Xx8BsuZttc5 | varanasi | naukri | 3 | 3 | $0.0022 |
| 0802_naukri_varanasi_telecaller.json | 9msRFhhOvXEe13loQ | varanasi | naukri | 18 | 18 | $0.0082 |
| 0803_naukri_varanasi_accounts_assistant.json | k1z7AOAEi6gA4MQuT | varanasi | naukri | 1 | 1 | $0.0014 |
| 0804_naukri_varanasi_home_tutor.json | SGeYeAelST1jLYZao | varanasi | naukri | 25 | 25 | $0.0110 |
| 0805_indeed_ranchi_electrician.json | xu2tnYMXAeapg1WJp | ranchi | indeed | 0 | 0 | $0.0010 |
| 0806_indeed_ranchi_fitter.json | YRgmRTVHFnXkF2i1L | ranchi | indeed | 1 | 1 | $0.0011 |
| 0807_indeed_ranchi_data_entry_operator.json | KV4vWghMqHOPExkyh | ranchi | indeed | 1 | 1 | $0.0011 |
| 0808_indeed_ranchi_telecaller.json | C6MevLnk8A8YJufUf | ranchi | indeed | 4 | 4 | $0.0014 |
| 0809_indeed_ranchi_accounts_assistant.json | xY5RkmzeorjeH8Tdm | ranchi | indeed | 1 | 1 | $0.0011 |
| 0810_indeed_ranchi_home_tutor.json | 8PqMV9EFS4NFUXQzH | ranchi | indeed | 0 | 0 | $0.0010 |
| 0811_naukri_ranchi_electrician.json | liy6pZBEMzodVocFw | ranchi | naukri | 30 | 28 | $0.0130 |
| 0812_naukri_ranchi_fitter.json | 9B8A1pPnToySLiRef | ranchi | naukri | 2 | 2 | $0.0018 |
| 0813_naukri_ranchi_data_entry_operator.json | EjcGnPakl1YYPMjVp | ranchi | naukri | 8 | 7 | $0.0042 |
| 0814_naukri_ranchi_telecaller.json | dKlKqyoYK6hzed45A | ranchi | naukri | 20 | 20 | $0.0090 |
| 0815_naukri_ranchi_accounts_assistant.json | ZfEzZvmgLBB6qGB7c | ranchi | naukri | 2 | 2 | $0.0018 |
| 0816_naukri_ranchi_home_tutor.json | nvVsu2RjqXXZFifbz | ranchi | naukri | 8 | 7 | $0.0042 |
| 0817_indeed_bhubaneswar_electrician.json | 9fN7s5uFsl80NSsDZ | bhubaneswar | indeed | 3 | 3 | $0.0013 |
| 0818_indeed_bhubaneswar_fitter.json | d8P2vtJFN87MEBwps | bhubaneswar | indeed | 2 | 2 | $0.0012 |
| 0819_indeed_bhubaneswar_data_entry_operator.json | auD5jx9M8iEjNwLVM | bhubaneswar | indeed | 12 | 12 | $0.0022 |
| 0820_indeed_bhubaneswar_telecaller.json | WQ0l2YEdB8I3CxMI9 | bhubaneswar | indeed | 4 | 4 | $0.0014 |
| 0821_indeed_bhubaneswar_accounts_assistant.json | TSLqJu6RwzWBx3kbN | bhubaneswar | indeed | 1 | 1 | $0.0011 |
| 0822_indeed_bhubaneswar_home_tutor.json | qpAXGhCPkjFQXDFpc | bhubaneswar | indeed | 3 | 3 | $0.0013 |
| 0823_naukri_bhubaneswar_electrician.json | MoTCfafkhSUVZypjD | bhubaneswar | naukri | 30 | 29 | $0.0130 |
| 0824_naukri_bhubaneswar_fitter.json | MWz2ByXL3rvKZaK7a | bhubaneswar | naukri | 30 | 30 | $0.0130 |
| 0825_naukri_bhubaneswar_data_entry_operator.json | KgfulwhKvHn5f5p2V | bhubaneswar | naukri | 25 | 25 | $0.0110 |
| 0826_naukri_bhubaneswar_telecaller.json | PpGWnlh9mKdA5GNke | bhubaneswar | naukri | 20 | 20 | $0.0090 |
| 0827_naukri_bhubaneswar_accounts_assistant.json | GzzaRPujAWck7qRfg | bhubaneswar | naukri | 3 | 3 | $0.0022 |
| 0828_naukri_bhubaneswar_home_tutor.json | pPEeK74oupKTpvbqp | bhubaneswar | naukri | 25 | 25 | $0.0110 |
| 0829_indeed_guwahati_electrician.json | WsgG8c7Fus8g0bklm | guwahati | indeed | 2 | 2 | $0.0012 |
| 0830_indeed_guwahati_fitter.json | WvJKPKb5fKmtfQEph | guwahati | indeed | 0 | 0 | $0.0010 |
| 0831_indeed_guwahati_data_entry_operator.json | BR01CNQUpqLcKfT7y | guwahati | indeed | 1 | 1 | $0.0011 |
| 0832_indeed_guwahati_telecaller.json | naufLzxPZg7JCm7fh | guwahati | indeed | 5 | 5 | $0.0015 |
| 0833_indeed_guwahati_accounts_assistant.json | XefiaKnwlbVrSCXWo | guwahati | indeed | 2 | 2 | $0.0012 |
| 0834_indeed_guwahati_home_tutor.json | xN5eCqeCDh9pQgNBW | guwahati | indeed | 2 | 2 | $0.0012 |
| 0835_naukri_guwahati_electrician.json | bhuPEAcNewW6NcWvO | guwahati | naukri | 2 | 2 | $0.0018 |
| 0836_naukri_guwahati_fitter.json | xuzgMYQuh0ywfJx1D | guwahati | naukri | 1 | 1 | $0.0014 |
| 0837_naukri_guwahati_data_entry_operator.json | JLrFReMfDfhr1VOWT | guwahati | naukri | 24 | 24 | $0.0106 |
| 0838_naukri_guwahati_telecaller.json | UwwXM11V1fUJyT8MJ | guwahati | naukri | 20 | 20 | $0.0090 |
| 0839_naukri_guwahati_accounts_assistant.json | FV1NezYS1mJvwThoJ | guwahati | naukri | 3 | 3 | $0.0022 |
| 0840_naukri_guwahati_home_tutor.json | guzipHp1625irHLaJ | guwahati | naukri | 4 | 4 | $0.0026 |
| 0841_indeed_agra_electrician.json | eGUyVxoHWqtHkR4db | agra | indeed | 1 | 1 | $0.0011 |
| 0842_indeed_agra_fitter.json | NJ1rdNXP276WIghDE | agra | indeed | 0 | 0 | $0.0010 |
| 0843_indeed_agra_data_entry_operator.json | lvlMLcC2jwbBaytdU | agra | indeed | 1 | 1 | $0.0011 |
| 0844_indeed_agra_telecaller.json | CvYnUva7Nnp9SAZ1h | agra | indeed | 0 | 0 | $0.0010 |
| 0845_indeed_agra_accounts_assistant.json | Z9UQOFR4Ul6PeE4Gi | agra | indeed | 1 | 1 | $0.0011 |
| 0846_indeed_agra_home_tutor.json | cD4SW3x9DDMG1T4yq | agra | indeed | 1 | 1 | $0.0011 |
| 0847_naukri_agra_electrician.json | JEtYgIrfShfTQoNGa | agra | naukri | 30 | 29 | $0.0130 |
| 0848_naukri_agra_fitter.json | Y5oGhRkOsuZMu70Cd | agra | naukri | 30 | 29 | $0.0130 |
| 0849_naukri_agra_data_entry_operator.json | 4TN4sox0hQoNpRNGo | agra | naukri | 2 | 2 | $0.0018 |
| 0850_naukri_agra_telecaller.json | fI5geWwqpiFahXhxB | agra | naukri | 20 | 20 | $0.0090 |
| 0851_naukri_agra_accounts_assistant.json | FCfK9YLimVaaO0bgH | agra | naukri | 25 | 25 | $0.0110 |
| 0852_naukri_agra_home_tutor.json | UOJJovqvaGPxWMlLU | agra | naukri | 10 | 10 | $0.0050 |
| 0743 re-run (verification, no seed file) | DrI2N5iMDAb5j1YVw | bhopal | naukri | 31 | 0 | $0.0134 |

Runs with a seed file: **252** of 252 planned.

Estimated spend for this refresh: **$1.560** ($1.546 in the seed files, $0.0134 for the verification run).

### Notes on this refresh

* **Agra came three weeks later.** Apify's monthly usage cap stopped the 12 Agra runs (0841-0852) on
  2026-10-27; they were collected on 2026-11-17, once the cap reset, with the plan's own inputs. So Agra's
  ads are dated up to 2026-11-14 while the other 20 cities stop at 2026-10-26. The export keeps roughly
  three months, so this cost no other city anything: `job_listings.csv` went 4,848 -> 4,859 rows, Agra
  38 -> 74, and four cities moved by one row through de-duplication.
* **Naukri widens the search when a city has nothing.** For a city + role with no fresher ads, the actor
  returns ads from all over India instead of an empty list. Clearest in `0743_naukri_bhopal_accounts_assistant`
  (50 items, none in Bhopal), `0811_naukri_ranchi_electrician`, and the Agra runs `0847` (electrician) and
  `0848` (fitter), where all 29 kept items each are from other cities. A second Bhopal run with the same
  input behaved the same way, so it is the actor, not the input. Those items are kept as collected and
  carry `location: "(outside the city)"`; `parse` drops them (`not_target_city`).
* **Naukri ads with no date.** Internship ads sometimes have `createdDate: 0`, which the converter turns
  into `posted_at: 1970-01-01` (37 items in 17 files). They are outside the export window, so none reach
  `job_listings.csv` - checked after each rebuild.
* Three runs returned an empty dataset for a real search (`0805`, `0810`, `0830`), as did the Agra Indeed
  runs `0842` and `0844`: the seed files are present with `"items": []`. Indeed has very little in Agra -
  6 runs returned 4 ads in total.
* Rebuild after this refresh: `import-firecrawl-seed`, `import-apify-seed`, `parse`, `tag`, `export`.
