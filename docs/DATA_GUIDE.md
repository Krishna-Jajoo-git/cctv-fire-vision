# Data Guide for a Rookie (start here)

This file explains, in plain words, where the data comes from and what to do on Day 1–2.
No prior knowledge assumed.

---

## 1. "Scraping" — what it is and why it is not step one

**Scraping** = automatically downloading videos from websites (YouTube, etc.) into a folder.
It gives you **raw video**, not training data.

To train YOLO you need, for each image, a **rectangle drawn around every fire/smoke**. That is called
**labeling** (or annotation). A scraped video has zero rectangles. Drawing them by hand takes about
**10–20 seconds per image**, so 5,000 images = 15–25 hours. That is the real bottleneck, not scraping.

**So the efficient order is:**

1. **Train** on a public dataset that already has boxes → no labeling needed.
2. **Demo/test** on your own room videos + a few public clips → no labeling needed for the demo.
3. **Label only a small test set** (~100–200 frames) so you can measure TTD/FAH honestly.

Scraping is optional and only for demo clips. Do it last.

---

## 2. The three buckets of data

| Bucket | What | Source | Do we label it? |
|---|---|---|---|
| **A. Training** | ~20k images with fire/smoke boxes | D-Fire (already labeled) | No, boxes included |
| **B. Demo / test video** | Your room camera + public clips | Your camera, D-Fire surveillance videos | No (only a timestamp for TTD) |
| **C. Small honest test set** | 100–200 frames with boxes | Pick frames from bucket B | Yes, by hand (3–5 hours) |

---

## 3. Step-by-step on your MacBook (Day 1)

### 3a. Install the tools (one time)

Open Terminal. Run these one line at a time. If a command asks for a password, type your Mac password
(it stays invisible) and press Enter.

```bash
# Homebrew: the Mac package installer. Skip if `brew --version` already works.
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# ffmpeg: turns videos into frames
brew install ffmpeg

# Go to the project folder
cd "/Users/meetagrawal/Documents/NVIDIA /cctv-fire-vision"

# A private Python environment for this project
python3 -m venv .venv
source .venv/bin/activate

# Python packages: YOLO, OpenCV, downloader
pip install --upgrade pip
pip install ultralytics opencv-python pyyaml pandas tqdm yt-dlp
```

Check it worked:

```bash
python -c "import torch, ultralytics; print(torch.__version__, torch.backends.mps.is_available())"
```

You want `True` at the end (that is the Mac GPU). It is fine if it says `False`; training happens on
the B200 anyway.

### 3b. Download D-Fire (labeled training data)

Pick **one**:

- **Easiest (Kaggle):** https://www.kaggle.com/datasets/sayedgamal99/smoke-fire-detection-yolo
  Download the zip, unzip it into `data/raw/d-fire/`.
- **Original links (OneDrive):** https://github.com/gaiasd/DFireDataset#download-links
  Use “D-Fire dataset (only images and labels)” or “Training, validation and test sets”.

After unzipping you should see something like:

```
data/raw/d-fire/
├── images/train/   (jpg files)
├── images/val/
├── labels/train/   (txt files with the same names as the images)
└── labels/val/
```

Open one `labels/.../xyz.txt`. Each line looks like:

```
1 0.503125 0.441667 0.078125 0.116667
```

Meaning: `class  x_center  y_center  width  height`, all between 0 and 1.
`0` = fire, `1` = smoke (check the dataset's `data.yaml`). That is the whole "unit" question — the
smoke is a rectangle, nothing physical.

If your download has no `data.yaml`, create one:

```yaml
path: data/raw/d-fire
train: images/train
val: images/val
names:
  0: fire
  1: smoke
```

### 3c. Get a few demo videos (optional scraping)

D-Fire provides **surveillance videos** already:
https://github.com/gaiasd/DFireDataset#download-links → “Some surveillance videos”.

If you still want a YouTube clip for demo only:

```bash
# Download one video (demo use only; check the site's terms and the video's license;
# do not redistribute it publicly)
yt-dlp -f "bv*[height<=720]+ba/b[height<=720]" \
  -o "data/raw/web/%(title)s.%(ext)s" "PASTE_URL_HERE"

# Extract 2 frames per second as jpg images
ffmpeg -i "data/raw/web/some_video.mp4" -vf fps=2 "data/processed/web/some_video/%05d.jpg"
```

Keep a `data/raw/web/SOURCES.md` file with the URL and date for each clip. This matters for your report.

**Rule for the report:** the training data is D-Fire (public, labeled). Your own/scraped clips are
test/demo only. That is honest and defensible.

### 3d. Record your own room camera (negatives)

1. Point your phone or laptop camera at the room. Record 30–60 minutes of **normal** activity.
2. Change the conditions on purpose: lights on/off, curtains, someone walking, a kettle's steam,
   a phone flashlight, a fan, a hazy window. These are the false-alarm cases.
3. Copy the file into `data/raw/room/`.
4. **Do not burn anything indoors.** For positive fire/smoke demo, use the D-Fire videos or, if you
   must shoot your own, do it outdoors with adult supervision, water/extinguisher nearby, and keep
   the camera far away. A smoke machine makes fog, which is a *negative* (hard negative) example.

### 3e. Log the physical detector (for TTD)

A smoke detector gives only **alarm on/off**, not a “smoke amount”. That is fine — you only need the
**time it started**, to compare with the model's alert time.

Simplest method: start recording the room video, and when the detector alarms, write down the time
(or clap once in front of the camera — the clap marks the moment in the video). For the demo, you can
also just mark the first frame where smoke becomes visible.

TTD = (time of first model alert) − (time smoke became visible). Positive = late, negative = early.

### 3f. Label the small test set (bucket C)

Use **Roboflow** (web, easiest) or **CVAT** (free, runs locally). Both export YOLO format.

Rules for drawing boxes:
- One box per visible plume/flame, tightly around the whole visible part.
- Smoke class for smoke, fire class for flames. If both are present, draw both.
- Do not label reflections, lens flare, or steam.
- If the image has no fire/smoke, save an **empty** `.txt` file (that is a valid negative).

Label ~100–200 frames from 10–20 different clips. 3–5 hours. This is your honest test set.

---

## 4. Folder layout to aim for

```
data/
├── raw/
│   ├── d-fire/          # downloaded labeled dataset (do not edit)
│   ├── room/            # your normal-room videos
│   └── web/             # optional demo clips + SOURCES.md
├── processed/           # frames extracted at 2–3 FPS
├── labels/              # your hand labels for the small test set
└── manifests/
    └── split.json       # which video goes to train/val/test
```

**Split by whole video, not by frame.** If frames from the same video appear in both train and test,
your scores will be fake. D-Fire ships a split; use it for training, and keep your room videos
completely out of training so the test is honest.

---

## 5. How this fits your machines

| Machine | Job | Notes |
|---|---|---|
| MacBook M2 | Write code, small tests, dashboard, demo | Can run YOLO inference at a few FPS. Good enough to show live alerts. |
| B200 (part of the day) | Training only | Start a run, save the weights to your Mac/Drive before the session ends. Never store the only copy on the B200. |
| Control-center PC (later) | Real deployment | Normal PC with a GPU; runs the same code. |
| Raspberry Pi / ESP32 | Siren/relay only | Cannot run YOLO; they receive an MQTT “siren on” message. |

---

## 6. What to do today (in order)

1. Run the install block in 3a. Fix errors one at a time.
2. Download D-Fire and unzip to `data/raw/d-fire/`. Open 3 label files to see the format.
3. Download the D-Fire surveillance videos (demo material).
4. Record 30 minutes of your room as negatives.
5. Stop. Data collection is done for now. Next session: extract frames and train the first YOLO.

Do not start by scraping hundreds of YouTube videos. You will spend two days and still have nothing
to train on.
