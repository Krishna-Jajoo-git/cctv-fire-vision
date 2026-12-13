import { CtaBand, Eyebrow, Section } from './SiteLayout'
import { PLACE_GROUPS } from './places'
import { btnPrimary, btnSecondary, href } from './siteLinks'

/** The four steps from camera to alert, shown as numbered cards. */
const STEPS = [
  { icon: 'videocam', title: 'Cameras', text: 'Connect the CCTV, USB or phone cameras you already have. No new hardware.' },
  { icon: 'visibility', title: 'Detect', text: 'A trained vision model looks for flame and smoke in every camera, twice a second.' },
  { icon: 'timeline', title: 'Confirm over time', text: 'One odd frame never raises an alarm. Fire or smoke has to persist in the same place first.' },
  { icon: 'notifications_active', title: 'Alert', text: 'You are alerted on your phone, and again each time the fire grows to the next stage.' },
]

/** What the system does, as six capability cards. Every line describes something that is built. */
const CAPABILITIES = [
  { icon: 'local_fire_department', title: 'Fire and smoke detection', text: 'One model finds both flame and smoke, and marks where on the picture.' },
  { icon: 'rule', title: 'Confirmation over time', text: 'An alert needs repeated detections in the same camera, so a flicker or a passing glare stays quiet.' },
  { icon: 'filter_alt', title: 'Learns its surroundings', text: 'A new camera first learns what the place looks like. Still patches that look like smoke, such as a wall or a reflection, are remembered and ignored. Fire and moving smoke never are.' },
  { icon: 'stairs', title: 'Alert stages', text: 'The alert steps up each time the fire grows, up to three stages, with a new phone alert at each step.' },
  { icon: 'tune', title: 'Tuned to each place', text: 'Four questions per camera set how long it watches and when it first alarms.' },
  { icon: 'smartphone', title: 'Phone alerts', text: 'Alerts are sent to a phone through a webhook you set up.' },
]

const STAGES = [
  { label: 'Stage 1', text: 'Fire or smoke is confirmed. You are notified right away, or once it grows where fire is part of normal work.' },
  { label: 'Stage 2', text: 'The fire has grown and stayed bigger. A new alert is sent.' },
  { label: 'Stage 3', text: 'It is still growing. Another alert is sent. Act now.' },
]

const PROCESS = [
  { title: 'Connect', text: 'Add a USB, phone, RTSP or video-file source from the dashboard.' },
  { title: 'Answer', text: 'Tell the system where the camera is and whether flame or smoke is normal there.' },
  { title: 'Watch', text: 'The camera is monitored. A fire that is confirmed starts at Stage 1.' },
  { title: 'Act', text: 'You get a phone alert at each stage. The dashboard shows the stage and where the fire is.' },
]

const FAQ = [
  {
    q: 'What does CCTV Fire Vision do?',
    a: 'It watches camera video for flame and smoke, checks that the detection lasts, and sends an alert that steps up as the fire grows.',
  },
  {
    q: 'Do I need new cameras?',
    a: 'No. It works with USB cameras, phone cameras over Wi-Fi, RTSP network cameras and video files.',
  },
  {
    q: 'How accurate is it?',
    a: 'It is a prototype. On a public test set the model found about 66% of fires and 79% of smoke. On 14.8 minutes of video with no fire, the alert logic raised about 4 false alarms an hour, and the statistical range is wide. It has not been tested on your cameras, so do not rely on it alone.',
  },
  {
    q: 'Does it replace smoke detectors and fire alarms?',
    a: 'No. It supplements certified detectors and alarms. Keep them.',
  },
  {
    q: 'Why does it ask where the camera is?',
    a: 'Smoke outdoors is rarely danger, while the same smoke in a warehouse matters straight away. Your answers change how long it watches and when it first alarms. They never switch detection off.',
  },
  {
    q: 'How do I try it?',
    a: 'Watch the demo for five recorded cameras, or log in to connect a camera of your own.',
  },
]

/**
 * Public homepage, in the order: hero, at a glance, how it works, what it does, places,
 * stages, process, questions, closing call to action.
 * Takes no inputs. Returns: the homepage content (the site frame is added by SiteLayout).
 */
export function Home() {
  return (
    <>
      <div className="bg-dark-surface-container-low border-b border-dark-outline-variant">
        <div className="max-w-6xl mx-auto px-4 lg:px-8 py-16 lg:py-24 flex flex-col gap-6">
          <Eyebrow>01 / Early fire and smoke detection</Eyebrow>
          <h1 className="font-display text-4xl lg:text-6xl leading-tight max-w-4xl">
            Early fire and smoke detection from the cameras you already have.
          </h1>
          <p className="text-[18px] text-dark-on-surface-variant max-w-2xl">
            Most cameras only record. CCTV Fire Vision watches them for flame and smoke, ignores what only looks
            like fire, and tells you early, then again as it grows.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <a href={href('demo')} className={btnPrimary}>
              Watch the demo
            </a>
            <a href={href('login')} className={btnSecondary}>
              Log in
            </a>
          </div>
        </div>
      </div>

      <Section>
        <dl className="grid gap-4 sm:grid-cols-3">
          {[
            ['3', 'alert stages, with a new phone alert at each step'],
            ['2 per second', 'frames checked on every camera (the default setting)'],
            ['4', 'kinds of camera: USB, phone, RTSP and video file'],
          ].map(([figure, label]) => (
            <div key={label} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-5 shadow-card">
              <dt className="font-headline text-3xl">{figure}</dt>
              <dd className="text-[15px] text-dark-on-surface-variant mt-1">{label}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section
        id="how"
        tinted
        eyebrow="02 / How it works"
        title="Every camera becomes a fire watcher. Most footage is never looked at."
        intro="Footage that nobody watches cannot warn anyone. The system watches every camera all the time and speaks up only when it is sure."
      >
        <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.title} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-5 flex flex-col gap-3">
              <span className="text-[13px] font-medium text-dark-on-surface-variant">0{i + 1}</span>
              <span className="material-symbols-outlined text-[28px] text-dark-tertiary" aria-hidden="true">
                {s.icon}
              </span>
              <h3 className="font-title text-[18px] font-semibold">{s.title}</h3>
              <p className="text-[15px] text-dark-on-surface-variant">{s.text}</p>
            </li>
          ))}
        </ol>
        <p>
          <a href={href('how-it-works')} className="inline-flex items-center min-h-11 font-semibold text-dark-tertiary hover:underline">
            See how it works in detail →
          </a>
        </p>
      </Section>

      <Section eyebrow="03 / What it does" title="One detection pipeline, built for a real building.">
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CAPABILITIES.map((c) => (
            <li key={c.title} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-6 flex flex-col gap-3">
              <span className="material-symbols-outlined text-[28px] text-dark-tertiary" aria-hidden="true">
                {c.icon}
              </span>
              <h3 className="font-title text-[18px] font-semibold">{c.title}</h3>
              <p className="text-[15px] text-dark-on-surface-variant">{c.text}</p>
            </li>
          ))}
        </ul>
      </Section>

      <Section
        tinted
        eyebrow="04 / Tuned to each place"
        title="The same smoke means different things in different places."
        intro="Places differ in how often a fire starts and how costly it is. Kitchens see fires often, homes see the most deaths, a server room rarely burns but loses a lot. Before a camera is connected you answer a few questions, and the system adjusts how long it watches and how readily it alarms."
      >
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {PLACE_GROUPS.map((p) => (
            <li key={p.key} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-5">
              <p className="text-[13px] font-semibold uppercase tracking-wide text-dark-tertiary">{p.risk}</p>
              <h3 className="font-title text-[16px] font-semibold mt-1">{p.name}</h3>
              <p className="text-[15px] text-dark-on-surface-variant mt-1.5">{p.behaviour}</p>
            </li>
          ))}
        </ul>
        <p className="text-[15px] text-dark-on-surface-variant max-w-3xl">
          Detection is never switched off: a fire that keeps growing always raises an alarm. These settings are
          starting values that have not yet been validated on real sites.
        </p>
        <p>
          <a href={href('solutions')} className="inline-flex items-center min-h-11 font-semibold text-dark-tertiary hover:underline">
            See all the places →
          </a>
        </p>
      </Section>

      <Section
        eyebrow="05 / An alert for every step up"
        title="A fire does not stay the same size, so the alert does not either."
        intro="The system tracks how big the fire gets and moves up a stage each time it grows, sending a new alert at every step, so you know whether it is getting better or worse."
      >
        <ol className="grid gap-4 md:grid-cols-3">
          {STAGES.map((s, i) => (
            <li key={s.label} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-6 flex flex-col gap-3">
              <span
                className={`self-start px-3 py-1 rounded-full text-[13px] font-semibold ${
                  i === 0 ? 'bg-warning text-on-warning' : 'bg-critical text-on-critical'
                }`}
              >
                {s.label}
              </span>
              <p className="text-[15px]">{s.text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section tinted eyebrow="06 / Process" title="From the first camera to the first alert.">
        <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {PROCESS.map((p, i) => (
            <li key={p.title} className="flex flex-col gap-2 border-t-2 border-dark-tertiary pt-4">
              <span className="text-[13px] font-medium text-dark-on-surface-variant">Step 0{i + 1}</span>
              <h3 className="font-title text-[18px] font-semibold">{p.title}</h3>
              <p className="text-[15px] text-dark-on-surface-variant">{p.text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="faq" eyebrow="07 / Questions" title="Answers before you ask.">
        <div className="flex flex-col max-w-3xl divide-y divide-dark-outline-variant border-y border-dark-outline-variant">
          {FAQ.map((f) => (
            <details key={f.q} className="group py-1">
              <summary className="flex items-center justify-between gap-4 min-h-12 py-2 cursor-pointer list-none font-title text-[17px] font-semibold">
                {f.q}
                <span className="material-symbols-outlined shrink-0 transition-transform group-open:rotate-180" aria-hidden="true">
                  expand_more
                </span>
              </summary>
              <p className="pb-4 text-[16px] text-dark-on-surface-variant">{f.a}</p>
            </details>
          ))}
        </div>
      </Section>

      <CtaBand />
    </>
  )
}
