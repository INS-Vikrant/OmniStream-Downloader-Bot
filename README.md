# 🎬 OmniStream Downloader Bot v2.0
> **A high-performance, AI-assisted Telegram bot for seamless multi-platform media extraction.**

[![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)](https://www.python.org/)
[![Telegram](https://img.shields.io/badge/Bot-TeleBot-0088cc?logo=telegram)](https://t.me/BotFather)
[![Engine](https://img.shields.io/badge/Engine-yt--dlp-red)](https://github.com/yt-dlp/yt-dlp)

---

## 🔍 What is this Code?
**OmniStream** is an advanced Telegram bot backend designed for high-speed media retrieval. It acts as a bridge between massive content platforms (YouTube, Instagram, Facebook) and your Telegram chat. 

The bot features a custom **dependency-injection system** that automatically installs required binaries like `ffmpeg` and `yt-dlp` on first run, making it truly "Plug-and-Play."

---

## 🚀 Why Use It?
Most media downloaders are cluttered with ads or fail on large files. This bot provides:
* **No Ads / No Tracking:** Pure, open-source media extraction.
* **Auto-Compression Engine:** If a video exceeds Telegram's limits, the bot utilizes a built-in `ffmpeg` pipeline to compress it without losing visual clarity.
* **Smart Dependency Management:** It self-heals by checking and installing missing Python packages automatically.

---

## 💎 Importance
In an era of restricted content and expiring stories, this tool serves as a personal media archiver.
1.  **Platform Agnostic:** One bot handles Reels, Shorts, and Watch videos simultaneously.
2.  **User Analytics:** Built-in JSON-based data management to track download statistics and user growth.
3.  **Atomic Operations:** File handling is done "atomically," ensuring your server remains clean of junk files via an automated `cleanup_file` routine.

---

## ⚙️ How It Works
The bot utilizes a sophisticated **Extraction-Compression-Delivery** pipeline:



1.  **URL Validation:** Sanitizes the input to ensure it is a public, supported link.
2.  **YDL Engine:** Leverages the `yt-dlp` core to extract the "Best" possible format (prioritizing MP4 for compatibility).
3.  **Size Guard:** Checks if the file is >700MB. If so, it triggers the **FFMPEG libx264** compression algorithm.
4.  **Metadata Injection:** Re-attaches the original video title and custom captions before delivery.

---

## 📊 Comparison: Why OmniStream?

| Feature | Standard Downloaders | OmniStream Bot |
| :--- | :--- | :--- |
| **Compression** | Manual / None | Automatic (CRF 28) |
| **File Cleanup** | Manual deletion | Auto-Purge after upload |
| **Admin Panel** | Basic / None | Full Stats & Activity Log |
| **Setup** | Complex | Auto-installing dependencies |
| **Quality** | Random | Optimized for Telegram |

---

## 🛠️ Installation & Setup

### 1. Prerequisites
* **Linux/Windows Server**
* **Python 3.10+**
* **FFMPEG:** Required for video compression (`sudo apt install ffmpeg`)

### 2. Clone & Configuration
```bash
git clone https://github.com/vikrant-project/OmniStream-Downloader-Bot
cd OmniStream-Downloader-Bot
```

Open `media_bot.py` and set your credentials:
* `BOT_TOKEN`: Get from @BotFather.
* `ADMIN_ID`: Your numerical Telegram ID for the Admin Panel.

### 3. Execution
```bash
python3 media_bot.py
```

---

## 🎨 Professional UI Preview
The bot uses **HTML Entity Formatting** for a sleek, boxed UI:
* 🟢 **Status Messages:** Animated "Processing" headers.
* 📊 **Stats Dashboard:** Tracks your personal download history.
* 👑 **Admin Command:** `/admin` provides a global overview of bot health and user activity.

---
**Disclaimer:** This tool is for personal use and archiving of public content only. Users are responsible for adhering to the copyright terms of the respective platforms.
