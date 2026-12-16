/**
 * The place groups a camera can be set up for, ordered roughly by how much of India's
 * recorded fire harm they carry. One list feeds the setup dialog, the home page and the
 * Solutions page so they never disagree.
 *
 * Each group says how likely a fire is there, with the Indian figure behind it (NCRB
 * "Accidental Deaths and Suicides in India", reported through news and data sites, plus
 * a few studies). Where no Indian figure was found, the text says so instead of using
 * foreign data. How the camera then behaves is the project's own reasoning and is an
 * unvalidated starting point, not a measured result. Full list: docs/DESIGN_AND_RESEARCH.md.
 */
export interface PlaceGroup {
  /** Key the backend maps to a preset (`location_profiles.place_to_preset`). */
  key: string
  /** Heading shown to people. */
  name: string
  /** Typical examples, shown under the heading. */
  examples: string
  /** Usual setting; pre-selects the indoors/outdoors answer. */
  environment: 'indoor' | 'outdoor'
  /** One line on how likely a fire is here. */
  risk: string
  /** The Indian statistic behind that line (or a plain "no figure found"). */
  fact: string
  /** What the camera does differently here. */
  behaviour: string
  /** Material Symbols icon name. */
  icon: string
}

export const PLACE_GROUPS: ReadonlyArray<PlaceGroup> = [
  {
    key: 'home',
    name: 'Homes and places where people sleep',
    examples: 'Houses and flats',
    environment: 'indoor',
    risk: 'Most recorded fires',
    fact: 'In 2022, 4,028 of India’s 7,566 recorded fire accidents (53%) were in homes. In 2024 it was 3,585 of 5,971 (60%).',
    behaviour: 'Flame is unusual, so it alerts at Stage 1.',
    icon: 'home',
  },
  {
    key: 'kitchen',
    name: 'Cooking and hot-work areas',
    examples: 'Kitchens, canteens, restaurants, workshops',
    environment: 'indoor',
    risk: 'Cooking is a growing cause',
    fact: 'Cooking gas cylinder and stove accidents were 23.6% of India’s fire deaths in 2024, up from 19.2% in 2015.',
    behaviour: 'Flame and smoke are normal here, so it alarms once the fire has clearly grown.',
    icon: 'skillet',
  },
  {
    key: 'server_room',
    name: 'Server, electrical, fuel and chemical rooms',
    examples: 'Server rooms, switch rooms, fuel and chemical stores',
    environment: 'indoor',
    risk: 'Electrical faults are a leading cause',
    fact: 'Electrical short circuits caused about 21% of fires at the end of one five-year review, up from 15%. Studies of Indian hospital fires also name short circuits as a common trigger.',
    behaviour: 'The most sensitive setting.',
    icon: 'electrical_services',
  },
  {
    key: 'warehouse',
    name: 'Storage, warehouses and factories',
    examples: 'Stockrooms, warehouses, factory halls',
    environment: 'indoor',
    risk: 'Crowding and wiring feed fires',
    fact: 'Factories had 149 of the 5,971 fire accidents recorded in 2024 (2.5%). A Bureau of Indian Standards compendium lists bad housekeeping, congestion and faulty wiring as causes, and notes cotton can heat up on its own.',
    behaviour: 'It is more sensitive here, so even a little smoke is noticed.',
    icon: 'warehouse',
  },
  {
    key: 'office',
    name: 'Offices, schools and shops',
    examples: 'Offices, classrooms, shops',
    environment: 'indoor',
    risk: 'Few recorded fires',
    fact: 'Commercial buildings had 241 of 7,566 fire accidents in 2022 (3%) and 277 of 5,971 in 2024 (5%). No separate figure for schools was found.',
    behaviour: 'A lone detection is more likely a look-alike, so it confirms a little longer.',
    icon: 'apartment',
  },
  {
    key: 'parking',
    name: 'Outdoor and open areas',
    examples: 'Yards, parking, entrances, loading bays',
    environment: 'outdoor',
    risk: 'Many look-alikes, little data',
    fact: 'India’s national fire table does not split out outdoor fires, so no Indian figure is given here.',
    behaviour: 'Sun, dust and vehicles cause look-alikes, so it watches longer before confirming.',
    icon: 'local_parking',
  },
]

/** Where the figures above come from, for the Solutions page. */
export const PLACE_SOURCES: ReadonlyArray<{ label: string; url: string }> = [
  {
    label: 'NCRB: Accidental Deaths and Suicides in India 2022 (Table 1.11 lists fires by place)',
    url: 'https://data.opencity.in/dataset/6af5e9d7-9de5-4689-9fe3-3418790bb0d5/resource/493c904b-d83b-48bc-bf55-678594ffffff/download/1701611156012adsi2022publication2022.pdf',
  },
  {
    label: 'Factly: fire accidents 2014 to 2022, by state and by place',
    url: 'https://factly.in/data-between-2014-2022-madhya-pradesh-maharashtra-and-gujarat-accounted-for-more-than-50-of-all-fire-accidents',
  },
  {
    label: 'Dataful: fire accident deaths in 2024 (cooking share, places)',
    url: 'https://insights.dataful.in/articles/nearly-6000-fire-accident-deaths-in-2024-despite-sharp-decline-in-accidents',
  },
  {
    label: 'IndiaSpend: deaths from electrical short circuits, five years to 2015',
    url: 'https://indiaspend.com/in-5-years-to-2015-48-increase-in-deaths-due-to-electrical-short-circuits-76663',
  },
  {
    label: 'Springer (2023): hospital fires in India since 2010',
    url: 'https://link.springer.com/article/10.1007/s11668-023-01668-x',
  },
  {
    label: 'Bureau of Indian Standards: fire safety compendium',
    url: 'https://www.services.bis.gov.in/tmp/compendium_2025-06-02-03-56-50.pdf',
  },
]
