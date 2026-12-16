# Research sources and what they say

Written 13 December 2026. This file lists every source used for the place groups and the market notes, what each one says, and how far to trust it.

**How these were gathered.** Every source below was found through web search and used from the search summary. None was opened and read in full by us, so every figure still needs checking against the original before it is quoted outside this project. Where the original is a table (NCRB), the table number is given so it can be checked quickly. Items marked *from memory* were not found by the search at all.

## 1. Fire by place in India (used in the app)

These feed `frontend/my-app/src/places.ts`, which drives the setup dialog, the home page and the Solutions page.

| # | Source | What we took from it | Trust |
| --- | --- | --- | --- |
| 1 | NCRB, *Accidental Deaths and Suicides in India (ADSI) 2022*, Table 1.11 "Place of occurrence wise number of fire accidents, persons injured and died". [PDF copy](https://data.opencity.in/dataset/6af5e9d7-9de5-4689-9fe3-3418790bb0d5/resource/493c904b-d83b-48bc-bf55-678594ffffff/download/1701611156012adsi2022publication2022.pdf) | Official source of the 7,566 fire accidents in 2022 and their split by place. We have not opened the table. | Best available, unread by us |
| 2 | Factly, [fire accidents 2014 to 2022](https://factly.in/data-between-2014-2022-madhya-pradesh-maharashtra-and-gujarat-accounted-for-more-than-50-of-all-fire-accidents) | 2022: 4,028 of 7,566 accidents in residential dwellings (53%), 241 (3%) in commercial buildings. Madhya Pradesh, Maharashtra and Gujarat together had over half of all fire accidents 2014 to 2022. | Secondary, quotes NCRB |
| 3 | Dataful, [fire accident deaths in 2024](https://insights.dataful.in/articles/nearly-6000-fire-accident-deaths-in-2024-despite-sharp-decline-in-accidents) | 2024: 5,971 accidents and 5,888 deaths; 3,585 in residential buildings, 277 in commercial, 149 in factories. Cooking gas cylinder and stove accidents were 23.6% of fire deaths in 2024, up from 19.2% in 2015. | Secondary, quotes NCRB |
| 4 | IndiaSpend, [deaths from electrical short circuits, five years to 2015](https://indiaspend.com/in-5-years-to-2015-48-increase-in-deaths-due-to-electrical-short-circuits-76663) | Share of fires caused by electrical short circuits rose from about 15% to nearly 21% while the count fell from about 2,500 to 1,943. | Old data (to 2015) |
| 5 | Springer, [hospital fire incidents in India since 2010](https://link.springer.com/article/10.1007/s11668-023-01668-x), *Journal of Failure Analysis and Prevention*, 2023 | Hospital fires occur frequently; short circuits are a common trigger; many hospitals lack basic fire protection. | Peer reviewed, built from media reports |
| 6 | Bureau of Indian Standards, [fire safety compendium](https://www.services.bis.gov.in/tmp/compendium_2025-06-02-03-56-50.pdf) | For factories and warehouses: bad housekeeping, congestion and faulty wiring are causes; cotton can heat up on its own. | Standards body, general statement, no counts |

**Conflicts to be aware of.** Search summaries disagreed on whether 7,435 was the 2022 death count or the injured count (the 2022 total is described as 7,566 accidents). We do not quote a 2022 death total. Counts differ by year (7,566 accidents in 2022, 5,971 in 2024), so the two years are shown separately and never mixed.

### Gaps (we found no Indian figure)

- **Outdoor and open fires.** The NCRB table is by building type and does not count vegetation, vehicle or yard fires the same way. The app says "no Indian figure" for this group.
- **Schools and educational buildings.** No separate Indian figure was found.
- **Deaths by place in 2022.** Only counts of accidents by place were found, not deaths by place. A 2020 commercial figure (163 deaths against 330 in 2019) appeared in one summary and is not used.
- **Server rooms, fuel and chemical stores.** No Indian count by this type. The group rests on the electrical short-circuit share (source 4) and on hospital studies, which is indirect.

### US sources used earlier, no longer shown

The first version of the place groups used US statistics. They were removed from the app on 13 December because the project is for India. They remain here only so nothing is lost:

- USFA, Nonresidential building fires, and Outside and vehicle fires; NFPA, *Fire Loss in the United States* (2018, hosted by the Maine State Fire Marshal). Figures used: cooking 30% of non-residential fires; storage 24% of non-residential fire deaths; non-residential 8% of fires but 20% of dollar loss; educational properties about 1% of structure fires; outside fires 46% (NFPA 2013 split).

## 2. Cameras in India: how many, and where

**There is no reliable national count of installed cameras, and none for private ones.** What exists:

| Source | Finding |
| --- | --- |
| [Mordor Intelligence, India CCTV market](https://www.mordorintelligence.com/industry-reports/india-cctv-market) | Government is about 38% of 2025 revenue, industrial and manufacturing about 29%. Residential and smart-home deployments are growing fastest (20.15% a year to 2031). A separate Mordor report gives commercial facilities 28.05% of the video surveillance market in 2025. Paid market research; shares differ between publishers and the two reports use different splits. |
| [Factly, cameras available to the police](https://factly.in/of-all-the-cctv-cameras-available-to-the-police-in-india-64-in-telangana) | About 4.27 lakh cameras with the police on 1 January 2019, 64.4% of them in Telangana. Police cameras only. |
| Ken Research (via search summary) | More than 84,000 cameras installed under the Smart Cities Mission across 100 cities by March 2025. |
| Delhi CCTV project (via search summary) | Over 2.5 lakh cameras by early 2024, public. Do not add to the smart-city figure; they count different things. |
| Household survey of 12 states and UTs (via search summary) | 51% of respondents said CCTV was installed in their home or colony. Sample and method not checked. |
| [Business Insider India](https://www.businessinsider.in/one-third-of-the-cctv-cameras-in-indias-capital-arent-functional-according-to-the-citys-police/articleshow/66162389.cms) (2018) | One third of Delhi's cameras were not working, per Delhi police. Old. |

**What can be said safely:** public cameras are well documented and concentrated in a few cities; private cameras (shops, factories, housing societies, offices) are the bulk and are uncounted. Government and industrial users carry the most spending.

## 3. Where the system is most useful (our reading, not a research finding)

This combines sections 1 and 2. It is reasoning, not a measured result, and should be treated as a hypothesis to test with real sites.

1. **Factories, warehouses and storage.** Industrial users are about 29% of camera spending, the causes named (congestion, housekeeping, wiring, self-heating stock) develop visibly as smoke, and a fire spreads fast on stored goods. Best match of cameras present and a risk smoke can show on camera. Needs the sensitive setting and care with dust and steam look-alikes.
2. **Shops, offices and other commercial buildings.** Commercial sites are about 28% of camera spending, are heavily camera-covered, and had 3 to 5% of recorded fires. Lower fire rate, but cameras are already there, so the cost of adding the check is low. Staff are present, so the main value is out-of-hours cover.
3. **Housing society common areas, entrances and parking.** Homes are 53 to 60% of recorded fires, but cameras are usually outside the dwelling (gates, lobbies, basements, parking). The system can watch those, not the kitchen or bedroom where most home fires start. Real but partial fit.
4. **Electrical and server rooms, hospital plant rooms.** Short circuits are a leading named cause. Few such rooms have cameras, but where they exist the early-warning value is high. Smoke from an electrical fault may appear before flame.
5. **Weakest fit: public street cameras.** Government cameras are the largest group, but they watch roads and public spaces, so the fire that matters (inside buildings) is out of view, and outdoor look-alikes (dust, exhaust, sun) are the hardest case for this detector.

**Limits that apply everywhere:** the system sees only what the camera sees; it does not replace smoke detectors or alarms; and the detector was trained on D-Fire and checked on MIVIA clips, neither of which is Indian footage. Night, smoky air and crowded scenes are untested here. See `docs/PROBLEMS.md`.

## 4. Research papers on camera-based fire and smoke detection

Found by search; abstracts only. They support the design choices (confirm over time, filter look-alikes) but were not used to set any number.

| Paper | Why it is relevant |
| --- | --- |
| Elhanashi et al., *Applied Sciences*, Sep 2025: [review of fire detection models, datasets and challenges](https://mdpi.com/2076-3417/15/18/10255) | States that sensor-based and vision-based systems often have high false alarm rates. Supports the persistence gate. |
| *Fire*, Aug 2023: [Video fire detection methods based on deep learning](https://www.mdpi.com/2571-6255/6/8/315/xml) | Handcrafted features struggle when smoke or flame appearance changes with lighting and fuel. Supports using a learned detector. |
| University of Pisa review, 2025: [CNNs and object detectors (YOLO, Faster R-CNN) and spatiotemporal models](https://arpi.unipi.it/handle/11568/1327716) | Closest match to this project's YOLO plus temporal design. |
| *Artificial Intelligence Review* 2025: [UAV-based fire management with deep learning](https://link.springer.com/article/10.1007/s10462-025-11415-3) | Names steam, dust and cooking as false-alarm sources for sensor-only systems. |
| *Information*, 2024: [Forest fire detection review](https://www.mdpi.com/2078-2489/15/9/538/html) | Camera, video and satellite methods 2013 to 2023; background only. |
| Springer 2023 hospital review (section 1, source 5) and the 2025 [Cureus review](https://assets.cureus.com/uploads/original_article/pdf/344160/20250315-159542-6mmrw4.pdf) | India-specific causes; the Cureus paper notes there is no central registry of hospital fires in India. |
| NIDM, [Fires in India: learning lessons for urban safety](https://ksndmc.org/Content/Documents/General/Fires_in_India_2020.pdf) (2020) and [NIDM journal, Jul to Dec 2022](https://nidm.gov.in/journal/PDF/Journal/NIDMJOURNAL_JulDec2022/NIDMJOURNAL_JulDec2022c.pdf) | Indian fire-disaster context; reported to rely on NIDM and press data. |

### Datasets and tools behind the detector (from memory, not found by search; verify before citing)

- **D-Fire**, Venâncio et al., on fire and smoke detection for low-power devices (*Neural Computing and Applications*, about 2022). The checkpoint `models/best.pt` was trained only on it (21,527 images).
- **MIVIA fire detection dataset**, Foggia, Saggese and Vento, IEEE Transactions on Circuits and Systems for Video Technology, 2015. Used for the video tests and the demo clips. Licence unconfirmed.
- **Ultralytics YOLO11** (detector architecture).

## 5. Still to do on research

- Open NCRB ADSI 2022 Table 1.11 and the 2023 and 2024 tables, and copy the exact counts by place, including deaths by place and hospitals, educational and public places.
- Find an Indian source for outdoor, vehicle and vegetation fires (state fire services, NDMA, or NIDM).
- Find a real count of private cameras by sector (industry bodies, or a government survey), or run our own short survey of target customers.
- Read the D-Fire and MIVIA papers and confirm their licences.
- Find Indian-scene footage (for example Indian kitchens, godowns, housing society CCTV) for testing; none of the test footage is Indian.
