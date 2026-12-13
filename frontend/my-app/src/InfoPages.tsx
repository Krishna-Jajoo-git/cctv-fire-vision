import { useState, type ReactNode } from 'react'
import { PLACE_GROUPS, PLACE_SOURCES } from './places'
import { CtaBand, PageHero, Section } from './SiteLayout'
import { btnPrimary, btnSecondary, href } from './siteLinks'

/** Repository where questions and pilot requests are taken. */
const REPO_URL = 'https://github.com/meeta13-byte/cctv-fire-vision'

/** One row of the detection pipeline, shown on "How it works". */
const PIPELINE = [
  {
    title: '1. Read the camera',
    text: 'Frames are sampled from each camera, 2 per second by default. USB, phone, RTSP and video-file sources are supported.',
  },
  {
    title: '2. Detect flame and smoke',
    text: 'A YOLO11s model trained on fire and smoke images marks any flame or smoke it sees, with a confidence score.',
  },
  {
    title: '3. Learn the surroundings, drop look-alikes',
    text: 'A new camera first spends about 20 seconds learning what the place looks like. Still patches that look like smoke, such as a wall, a lamp or a reflection, are remembered and ignored. Fire and smoke that moves or grows never are.',
  },
  {
    title: '4. Confirm over time',
    text: 'A detection has to appear in enough recent frames before it counts. How many, and how sure each one must be, depends on the place.',
  },
  {
    title: '5. Track growth',
    text: 'Once confirmed, the system measures how big the detection is. If it stays clearly bigger, the stage goes up, to a maximum of 3.',
  },
  {
    title: '6. Alert',
    text: 'The dashboard shows the stage and where the fire is. A text alert goes out through a webhook at each new stage.',
  },
]

/**
 * "How it works" page: the pipeline step by step, the stages, and the limits.
 * Takes no inputs. Returns: the page content.
 */
export function HowItWorks() {
  return (
    <>
      <PageHero
        eyebrow="How it works"
        title="From a camera frame to a phone alert, in six steps."
        intro="Every step exists to keep real fires and fire-like things apart. Here is what happens, in order."
      />
      <Section>
        <ol className="grid gap-4 md:grid-cols-2">
          {PIPELINE.map((p) => (
            <li key={p.title} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-6 shadow-card">
              <h2 className="font-title text-[18px] font-semibold">{p.title}</h2>
              <p className="text-[15px] text-dark-on-surface-variant mt-2">{p.text}</p>
            </li>
          ))}
        </ol>
      </Section>
      <Section
        tinted
        eyebrow="Alert stages"
        title="Three stages, set by how the fire grows."
        intro="Stage size is a rule of thumb based on how much the detection box has grown. It is not a measured size or temperature."
      >
        <ol className="grid gap-4 md:grid-cols-3">
          <Stage label="Stage 1" tone="warning" text="Confirmed fire or smoke. Where fire is normal work, this waits until the fire has grown." />
          <Stage label="Stage 2" tone="critical" text="The detection has grown by about a third to a half and stayed there." />
          <Stage label="Stage 3" tone="critical" text="It has grown again. Act now." />
        </ol>
      </Section>
      <Section eyebrow="Limits" title="What it does not do.">
        <ul className="grid gap-3 max-w-3xl text-[16px] list-disc pl-5 marker:text-dark-tertiary">
          <li>It does not replace smoke detectors, sprinklers or alarms.</li>
          <li>It sees only what a camera sees: no smoke behind a wall, nothing in the dark if the camera cannot see.</li>
          <li>It can miss fires and raise false alarms. The numbers are on the homepage.</li>
          <li>The place settings are starting values and have not been validated on real sites.</li>
        </ul>
      </Section>
      <CtaBand />
    </>
  )
}

/** A stage card. Inputs: label, colour tone and text. Returns: the list item. */
function Stage({ label, tone, text }: { label: string; tone: 'warning' | 'critical'; text: string }) {
  return (
    <li className="rounded-xl border border-dark-outline-variant bg-dark-surface p-6 flex flex-col gap-3">
      <span
        className={`self-start px-3 py-1 rounded-full text-[13px] font-semibold ${
          tone === 'warning' ? 'bg-warning text-on-warning' : 'bg-critical text-on-critical'
        }`}
      >
        {label}
      </span>
      <p className="text-[15px]">{text}</p>
    </li>
  )
}

/**
 * "Solutions" page: the place groups, ordered by how likely and how costly a fire is,
 * and how each one changes the settings. Takes no inputs. Returns: the page content.
 */
export function Solutions() {
  return (
    <>
      <PageHero
        eyebrow="Solutions"
        title="One system, tuned to where the camera is."
        intro="Places differ in how often a fire starts and how costly it is. The camera questions group places by that risk, not by what the building is called."
      />
      <Section>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {PLACE_GROUPS.map((p) => (
            <li key={p.key} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-6 flex flex-col gap-3 shadow-card">
              <span className="material-symbols-outlined text-[30px] text-dark-tertiary" aria-hidden="true">
                {p.icon}
              </span>
              <p className="text-[13px] font-semibold uppercase tracking-wide text-dark-tertiary">{p.risk}</p>
              <h2 className="font-title text-[18px] font-semibold">{p.name}</h2>
              <p className="text-[14px] text-dark-on-surface-variant">{p.examples}</p>
              <p className="text-[15px]">{p.fact}</p>
              <p className="text-[15px] text-dark-on-surface-variant">
                <strong className="font-semibold text-dark-on-surface">What the camera does:</strong> {p.behaviour}
              </p>
            </li>
          ))}
        </ul>
        <p className="text-[14px] text-dark-on-surface-variant max-w-3xl">
          The figures are Indian: NCRB fire records, as reported by the sources below, and a few studies. They are
          from different years and counted in different ways, so compare them loosely. India has no national figure
          for outdoor fires or for schools, so none is given. These are accident counts, not a measure of how
          much damage each place suffers.
        </p>
        <ul className="text-[14px] flex flex-col gap-1">
          {PLACE_SOURCES.map((s) => (
            <li key={s.url}>
              <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center min-h-11 text-dark-tertiary underline">
                {s.label}
              </a>
            </li>
          ))}
        </ul>
      </Section>
      <Section
        tinted
        eyebrow="The four questions"
        title="What it asks when you add a camera."
        intro="Four short questions set the starting values for that camera. You can change the answers later."
      >
        <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ['Where is it?', 'Pick the group that fits best.'],
            ['Indoors or outdoors?', 'Outdoor cameras watch longer before confirming.'],
            ['Is flame or smoke normal here?', 'None, flame, smoke or both. If yes, it waits for growth.'],
            ['How sensitive?', 'Low, normal or high.'],
          ].map(([q, a]) => (
            <li key={q} className="border-t-2 border-dark-tertiary pt-4">
              <h3 className="font-title text-[17px] font-semibold">{q}</h3>
              <p className="text-[15px] text-dark-on-surface-variant mt-1">{a}</p>
            </li>
          ))}
        </ol>
        <p className="text-[15px] text-dark-on-surface-variant max-w-3xl">
          Then the camera spends about 20 seconds learning its surroundings before it starts ignoring anything. Safety
          limits always apply: the watch time never exceeds 15 seconds, the first alarm never waits past Stage 2, and
          detection is never switched off. The values behind each place are starting points and have not been
          validated on real sites.
        </p>
      </Section>
      <CtaBand />
    </>
  )
}

/**
 * "About" page: what the project is, why, and where it stands today.
 * Takes no inputs. Returns: the page content.
 */
export function About() {
  return (
    <>
      <PageHero
        eyebrow="About"
        title="Cameras already watch the room. They should also warn you."
        intro="CCTV Fire Vision is a prototype that turns ordinary cameras into an early fire and smoke warning, with alerts that step up as a fire grows."
      />
      <Section eyebrow="Why we built it" title="A fire is easiest to stop in its first minute.">
        <div className="grid gap-8 lg:grid-cols-2 text-[16px] text-dark-on-surface-variant">
          <p>
            Smoke detectors need smoke to reach them. Cameras see a fire the moment it is in view, but nobody
            watches every screen. Software can watch all of them and speak up only when it is sure.
          </p>
          <p>
            The hard part is not seeing fire, it is not crying wolf. Sunsets, lamps, steam and cooking all look a
            little like fire. So the system confirms over time, filters out what does not move, and adapts to
            where the camera is.
          </p>
        </div>
      </Section>
      <Section tinted eyebrow="Where it stands" title="An honest status.">
        <dl className="grid gap-4 md:grid-cols-3">
          {[
            ['Built', 'Detection, confirmation, staged alerts, place settings, a dashboard and a demo.'],
            ['Measured', 'Model recall on a public test set, and false alarms on 14.8 minutes of fire-free video.'],
            ['Not yet done', 'Testing on real sites, validating the place settings, real sign-in, and a full phone-alert check.'],
          ].map(([t, d]) => (
            <div key={t} className="rounded-xl border border-dark-outline-variant bg-dark-surface p-6">
              <dt className="font-title text-[18px] font-semibold">{t}</dt>
              <dd className="text-[15px] text-dark-on-surface-variant mt-2">{d}</dd>
            </div>
          ))}
        </dl>
      </Section>
      <CtaBand />
    </>
  )
}

/** The fields of the pilot-request form, in order. */
interface ContactFields {
  name: string
  place: string
  cameras: string
  message: string
}

/**
 * "Contact" page. This prototype has no mail server, so the form builds a message
 * the visitor can copy into a GitHub issue. Nothing is sent from this page.
 * Takes no inputs. Returns: the page content.
 */
export function Contact() {
  const [fields, setFields] = useState<ContactFields>({ name: '', place: '', cameras: '', message: '' })
  const [errors, setErrors] = useState<Partial<Record<keyof ContactFields, string>>>({})
  const [draft, setDraft] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  /** Update one field and clear its error. Inputs: field name and value. Returns nothing. */
  function set(key: keyof ContactFields, value: string) {
    setFields((f) => ({ ...f, [key]: value }))
    setErrors((e) => ({ ...e, [key]: undefined }))
  }

  /** Validate, then build the message text. Input: the submit event. Returns nothing. */
  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const next: Partial<Record<keyof ContactFields, string>> = {}
    if (!fields.name.trim()) next.name = 'Enter your name.'
    if (!fields.message.trim()) next.message = 'Write a short message, for example what you would like to protect.'
    setErrors(next)
    if (Object.keys(next).length > 0) {
      // Move focus to the first field with a problem so it is announced.
      document.getElementById(next.name ? 'c-name' : 'c-message')?.focus()
      return
    }
    setDraft(
      [
        `Name: ${fields.name.trim()}`,
        `Place: ${fields.place.trim() || 'not given'}`,
        `Cameras: ${fields.cameras.trim() || 'not given'}`,
        '',
        fields.message.trim(),
      ].join('\n'),
    )
    setCopied(false)
  }

  /** Copy the built message to the clipboard. Returns nothing. */
  async function copy() {
    if (!draft) return
    try {
      await navigator.clipboard.writeText(draft)
      setCopied(true)
    } catch {
      setCopied(false) // The text stays selectable below, so it can be copied by hand.
    }
  }

  return (
    <>
      <PageHero
        eyebrow="Contact"
        title="Tell us what you want to protect."
        intro="This is a prototype with no mail server. The form below writes your message for you to post as an issue on the project page."
      />
      <Section>
        <div className="grid gap-10 lg:grid-cols-[1.2fr_1fr]">
          <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-5">
            <Field id="c-name" label="Name" required error={errors.name}>
              <input
                id="c-name"
                autoComplete="name"
                value={fields.name}
                onChange={(e) => set('name', e.target.value)}
                aria-invalid={errors.name ? true : undefined}
                aria-describedby={errors.name ? 'c-name-error' : undefined}
                className={inputClass}
              />
            </Field>
            <Field id="c-place" label="Place" hint="For example: a school kitchen, a warehouse.">
              <input id="c-place" value={fields.place} onChange={(e) => set('place', e.target.value)} className={inputClass} />
            </Field>
            <Field id="c-cameras" label="Number of cameras">
              <input
                id="c-cameras"
                inputMode="numeric"
                value={fields.cameras}
                onChange={(e) => set('cameras', e.target.value)}
                className={inputClass}
              />
            </Field>
            <Field id="c-message" label="Message" required error={errors.message}>
              <textarea
                id="c-message"
                rows={5}
                value={fields.message}
                onChange={(e) => set('message', e.target.value)}
                aria-invalid={errors.message ? true : undefined}
                aria-describedby={errors.message ? 'c-message-error' : undefined}
                className={inputClass}
              />
            </Field>
            <div>
              <button type="submit" className={btnPrimary}>
                Write my message
              </button>
            </div>
          </form>

          <aside aria-live="polite" className="flex flex-col gap-4">
            {draft ? (
              <div className="rounded-xl border border-dark-outline-variant bg-dark-surface-container-low p-5 flex flex-col gap-4">
                <h2 className="font-title text-[18px] font-semibold">Your message is ready</h2>
                <pre className="whitespace-pre-wrap break-words font-body text-[15px]">{draft}</pre>
                <p className="text-[14px] text-dark-on-surface-variant">Nothing has been sent. Copy it and post it on the project page.</p>
                <div className="flex flex-wrap gap-3">
                  <button type="button" onClick={() => void copy()} className={btnSecondary}>
                    {copied ? 'Copied' : 'Copy message'}
                  </button>
                  <a href={`${REPO_URL}/issues/new`} target="_blank" rel="noreferrer" className={btnPrimary}>
                    Open the project page
                  </a>
                </div>
              </div>
            ) : (
              <div className="rounded-xl border border-dark-outline-variant bg-dark-surface-container-low p-5 flex flex-col gap-3">
                <h2 className="font-title text-[18px] font-semibold">Other ways to reach us</h2>
                <p className="text-[15px] text-dark-on-surface-variant">
                  Questions, bugs and ideas are welcome on the{' '}
                  <a href={REPO_URL} target="_blank" rel="noreferrer" className="text-dark-tertiary underline">
                    project page
                  </a>
                  . Posting needs a GitHub account.
                </p>
              </div>
            )}
          </aside>
        </div>
      </Section>
    </>
  )
}

const inputClass =
  'w-full min-h-11 rounded-lg bg-dark-surface border border-dark-outline px-3 py-2.5 text-[16px] text-dark-on-surface'

interface FieldProps {
  id: string
  label: string
  required?: boolean
  hint?: string
  error?: string
  children: ReactNode
}

/**
 * A labelled form field with an optional hint and an error shown below it.
 * Inputs: FieldProps. Returns: the field element.
 */
function Field({ id, label, required, hint, error, children }: FieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[15px] font-medium">
        {label}
        {required && <span aria-hidden="true"> *</span>}
        {required && <span className="sr-only"> (required)</span>}
      </label>
      {hint && <p className="text-[14px] text-dark-on-surface-variant">{hint}</p>}
      {children}
      {error && (
        <p id={`${id}-error`} role="alert" className="text-[14px] text-critical">
          {error}
        </p>
      )}
    </div>
  )
}

/** A long-text page body with readable width. Input: the content. Returns: the section. */
function Prose({ children }: { children: ReactNode }) {
  return (
    <Section>
      <div className="max-w-3xl flex flex-col gap-6 text-[16px] [&_h2]:font-headline [&_h2]:text-2xl [&_h2]:mt-4 [&_p]:text-dark-on-surface-variant [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:text-dark-on-surface-variant [&_li]:mb-1.5">
        {children}
      </div>
    </Section>
  )
}

/**
 * Privacy page: what this prototype stores and sends. It describes the code as it is,
 * and is not legal advice or a finished policy.
 * Takes no inputs. Returns: the page content.
 */
export function Privacy() {
  return (
    <>
      <PageHero eyebrow="Legal" title="Privacy" intro="What this prototype stores and sends. It is a plain description of the code, not a finished legal policy." />
      <Prose>
        <h2>Video</h2>
        <p>
          Camera video is processed by the server you run. The prototype does not upload video to any other
          service. The server keeps the latest frame of each camera in memory for the dashboard, and a list of
          alert records while it runs.
        </p>
        <h2>Sign-in</h2>
        <p>
          Sign-in is a demo. The password is not checked, sent or stored, except that the admin account compares
          it in your browser. Your email address and role are kept in this browser tab until you close it.
        </p>
        <h2>Alerts</h2>
        <p>
          If you set a webhook address, each alert is sent to it as one line of text: the camera name, the alert
          state, the confidence and how long it has lasted. No images are sent. You choose where they go.
        </p>
        <h2>Contact form</h2>
        <p>The contact form sends nothing. It only builds text on your screen.</p>
        <h2>Tracking</h2>
        <p>This site sets no cookies and runs no analytics.</p>
      </Prose>
    </>
  )
}

/**
 * Terms page: the conditions of use for a prototype.
 * Takes no inputs. Returns: the page content.
 */
export function Terms() {
  return (
    <>
      <PageHero eyebrow="Legal" title="Terms of use" intro="Plain terms for a prototype. Read them before relying on any alert." />
      <Prose>
        <h2>A supplement, not a replacement</h2>
        <p>
          CCTV Fire Vision is an early prototype. Keep certified smoke detectors, fire alarms and sprinklers, and
          follow your local fire rules. Do not rely on this system as your only warning.
        </p>
        <h2>No guarantee</h2>
        <p>
          It can miss a fire and it can raise a false alarm. Alert stages are a rule of thumb, not a measured
          size. Place settings are starting values that have not been validated on real sites.
        </p>
        <h2>Your cameras</h2>
        <ul>
          <li>Only connect cameras you are allowed to use.</li>
          <li>Follow the law on recording people where your cameras point.</li>
        </ul>
        <h2>Demo clips</h2>
        <p>The demo uses recorded clips from a public fire dataset. They are not live and may carry their original watermark.</p>
        <p>
          <a href={href('contact')} className="text-dark-tertiary underline">
            Questions about these terms
          </a>
        </p>
      </Prose>
    </>
  )
}
