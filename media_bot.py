#!/usr/bin/env python3
import os
import sys
import json
import subprocess
import logging
import time
from datetime import datetime
from pathlib import Path
import importlib.util

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
BOT_TOKEN = "8365035425"
ADMIN_ID = 1600832237
DATA_FILE = os.path.join(os.getcwd(), "data.json")
DOWNLOAD_DIR = os.path.join(os.getcwd(), "downloads")
MAX_FILE_SIZE = 700 * 1024 * 1024  # 700MB Telegram limit

# Dependency checker and installer
def check_and_install_package(package_name, import_name=None):
    """Check if package is installed, install if missing"""
    if import_name is None:
        import_name = package_name
    
    spec = importlib.util.find_spec(import_name)
    if spec is None:
        logger.info(f"Package {package_name} not found. Installing...")
        try:
            subprocess.check_call([
                sys.executable, "-m", "pip", "install", package_name, "--quiet"
            ])
            logger.info(f"Successfully installed {package_name}")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to install {package_name}: {e}")
            return False
    else:
        logger.info(f"Package {package_name} already installed")
        return True

# Check and install dependencies
def setup_dependencies():
    """Setup all required dependencies"""
    required_packages = [
        ("yt-dlp", "yt_dlp"),
        ("pyTelegramBotAPI", "telebot")
    ]
    
    for package_name, import_name in required_packages:
        if not check_and_install_package(package_name, import_name):
            logger.error(f"Critical package {package_name} failed to install")
            sys.exit(1)

# Initialize dependencies
setup_dependencies()

# Now import after ensuring packages are installed
import telebot
from telebot import types
import yt_dlp

# Initialize bot
bot = telebot.TeleBot(BOT_TOKEN)

# Data management functions
def init_data_file():
    """Initialize data.json if it doesn't exist"""
    if not os.path.exists(DATA_FILE):
        logger.info(f"Creating new data file at {DATA_FILE}")
        with open(DATA_FILE, 'w') as f:
            json.dump({}, f)
    else:
        logger.info(f"Data file exists at {DATA_FILE}")

def load_data():
    """Load data from JSON file"""
    try:
        with open(DATA_FILE, 'r') as f:
            content = f.read().strip()
            if not content:
                return {}
            return json.loads(content)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning(f"Error loading data: {e}. Returning empty dict")
        return {}

def save_data(data):
    """Save data to JSON file atomically"""
    try:
        temp_file = DATA_FILE + '.tmp'
        with open(temp_file, 'w') as f:
            json.dump(data, f, indent=2)
        os.replace(temp_file, DATA_FILE)
        logger.info("Data saved successfully")
    except Exception as e:
        logger.error(f"Error saving data: {e}")

def update_user_stats(user_id, username):
    """Update user statistics"""
    data = load_data()
    user_key = str(user_id)
    
    if user_key not in data:
        data[user_key] = {
            "user_id": user_id,
            "username": username,
            "total_downloads": 0,
            "last_download_timestamp": None
        }
    
    data[user_key]["total_downloads"] += 1
    data[user_key]["last_download_timestamp"] = datetime.now().isoformat()
    data[user_key]["username"] = username
    
    save_data(data)
    return data[user_key]["total_downloads"]

# Download directory management
def ensure_download_dir():
    """Ensure download directory exists"""
    if not os.path.exists(DOWNLOAD_DIR):
        os.makedirs(DOWNLOAD_DIR)
        logger.info(f"Created download directory: {DOWNLOAD_DIR}")

def cleanup_file(filepath):
    """Delete a file safely"""
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            logger.info(f"Cleaned up file: {filepath}")
    except Exception as e:
        logger.error(f"Error cleaning up file {filepath}: {e}")

def is_url_public(url):
    """Check if URL is likely public (basic validation)"""
    url_lower = url.lower()
    
    # Reject private/restricted indicators
    private_indicators = [
        '/private/', '/p/', 'login', 'signin', 'authenticate',
        'restricted', 'members-only'
    ]
    
    for indicator in private_indicators:
        if indicator in url_lower:
            return False
    
    return True

def get_file_size(filepath):
    """Get file size in bytes"""
    try:
        return os.path.getsize(filepath)
    except Exception as e:
        logger.error(f"Error getting file size: {e}")
        return 0

def compress_video(input_path, output_path):
    """Compress video to reduce file size"""
    try:
        import subprocess
        cmd = [
            'ffmpeg', '-i', input_path,
            '-vcodec', 'libx264', '-crf', '28',
            '-preset', 'fast', '-y', output_path
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return True
    except Exception as e:
        logger.error(f"Compression failed: {e}")
        return False

def download_media(url, user_id):
    """Download media using yt-dlp"""
    ensure_download_dir()
    
    output_template = os.path.join(DOWNLOAD_DIR, f"{user_id}_%(title)s.%(ext)s")
    
    ydl_opts = {
        'outtmpl': output_template,
        'format': 'best[filesize<50M]/best',
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        'nocheckcertificate': True,
        'prefer_ffmpeg': True,
        'keepvideo': False,
        'merge_output_format': 'mp4',
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            if not os.path.exists(filename):
                # Try to find the actual file
                base_name = f"{user_id}_"
                for file in os.listdir(DOWNLOAD_DIR):
                    if file.startswith(base_name):
                        filename = os.path.join(DOWNLOAD_DIR, file)
                        break
            
            return filename, info.get('title', 'media')
    except Exception as e:
        logger.error(f"Download error: {e}")
        raise

# Bot handlers
@bot.message_handler(commands=['start'])
def handle_start(message):
    """Handle /start command"""
    user_name = message.from_user.first_name or "there"
    
    welcome_text = f"""╔═══════════════════════════╗
║   🎬 <b>MEDIA DOWNLOADER</b> 🎬   ║
╚═══════════════════════════╝

👋 Welcome <b>{user_name}</b>!

I can download media from popular platforms and send it directly to you!

<b>🌟 Supported Platforms:</b>
┣ 📺 YouTube (Videos & Shorts)
┣ 📸 Instagram (Public Posts & Reels)
┗ 📘 Facebook (Public Videos)

<b>✨ Features:</b>
• ⚡ Lightning fast downloads
• 🎯 Best quality available
• 🗜️ Auto-compression for large files
• 📊 Track your download stats
• 🔒 Secure & private

<b>🚀 How to use:</b>
Just send me any public media URL and I'll handle the rest!

<i>Note: Private or restricted content cannot be downloaded.</i>"""
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📊 My Stats", callback_data="stats"),
        types.InlineKeyboardButton("❓ Help", callback_data="help"),
        types.InlineKeyboardButton("ℹ️ About", callback_data="about"),
        types.InlineKeyboardButton("💡 Tips", callback_data="tips")
    )
    
    bot.reply_to(message, welcome_text, parse_mode='HTML', reply_markup=markup)

@bot.message_handler(commands=['stats'])
def handle_stats(message):
    """Handle /stats command"""
    user_id = message.from_user.id
    data = load_data()
    user_key = str(user_id)
    
    if user_key in data:
        stats = data[user_key]
        total = stats.get('total_downloads', 0)
        last_dl = stats.get('last_download_timestamp', 'Never')
        
        if last_dl != 'Never':
            try:
                dt = datetime.fromisoformat(last_dl)
                last_dl = dt.strftime('%d %b %Y, %I:%M %p')
            except:
                pass
        
        stats_text = f"""╔══════════════════════════╗
║      📊 <b>YOUR STATISTICS</b>      ║
╚══════════════════════════╝

👤 <b>User:</b> @{stats.get('username', 'N/A')}
🆔 <b>User ID:</b> <code>{user_id}</code>

📥 <b>Total Downloads:</b> {total}
🕐 <b>Last Download:</b> {last_dl}

{'🏆 Keep it up!' if total > 10 else '🌟 Start downloading more!'}"""
    else:
        stats_text = f"""╔══════════════════════════╗
║      📊 <b>YOUR STATISTICS</b>      ║
╚══════════════════════════╝

👋 <b>Welcome!</b>

You haven't downloaded anything yet.
Send me a URL to get started!

🎯 Supported platforms:
• YouTube
• Instagram  
• Facebook"""
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
    
    bot.reply_to(message, stats_text, parse_mode='HTML', reply_markup=markup)

@bot.message_handler(commands=['help'])
def handle_help(message):
    """Handle /help command"""
    help_text = """╔═══════════════════════════╗
║        ❓ <b>HOW TO USE</b>        ║
╚═══════════════════════════╝

<b>Step 1:</b> 📋 Copy a public media URL
<b>Step 2:</b> 📨 Send it to me
<b>Step 3:</b> ⏳ Wait for processing
<b>Step 4:</b> 📥 Receive your media!

<b>🎯 Supported URLs:</b>

<b>YouTube:</b>
• youtube.com/watch?v=...
• youtu.be/...
• youtube.com/shorts/...

<b>Instagram:</b>
• instagram.com/p/...
• instagram.com/reel/...

<b>Facebook:</b>
• facebook.com/watch/...
• fb.watch/...

<b>⚠️ Important Notes:</b>
• Only PUBLIC content works
• Private accounts are not supported
• Max file size: 50MB (auto-compressed if larger)
• Quality: Best available

<b>🔧 Commands:</b>
/start - Start the bot
/help - Show this help
/stats - View your statistics
/about - About this bot

<i>Having issues? Make sure the URL is public and correctly formatted.</i>"""
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
    
    bot.reply_to(message, help_text, parse_mode='HTML', reply_markup=markup)

@bot.message_handler(commands=['about'])
def handle_about(message):
    """Handle /about command"""
    about_text = """╔═══════════════════════════╗
║      ℹ️ <b>ABOUT THIS BOT</b>      ║
╚═══════════════════════════╝

<b>🤖 Media Downloader Bot</b>
<i>Version 2.0 - Enhanced Edition</i>

<b>🎯 Purpose:</b>
Download public media content from popular social platforms quickly and easily.

<b>💎 Features:</b>
• ⚡ Fast & reliable downloads
• 🎨 Beautiful user interface
• 📊 Personal statistics tracking
• 🗜️ Automatic file compression
• 🔒 Privacy-focused (no data sharing)

<b>⚙️ Technology Stack:</b>
• Python 3.10+
• yt-dlp (Media extraction)
• pyTelegramBotAPI (Bot framework)
• Running on Ubuntu 22.04

<b>📊 Bot Statistics:</b>
{get_bot_stats()}

<b>👨‍💻 Developer:</b> @soulcracks_owner
<b>📅 Last Updated:</b> December 2025

<i>Made with ❤️ for seamless media downloads</i>"""
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
    
    bot.reply_to(message, about_text, parse_mode='HTML', reply_markup=markup)

@bot.message_handler(commands=['admin'])
def handle_admin(message):
    """Handle /admin command - Admin only"""
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ Access denied. This command is for administrators only.")
        return
    
    data = load_data()
    total_users = len(data)
    total_downloads = sum(user.get('total_downloads', 0) for user in data.values())
    
    admin_text = f"""╔═══════════════════════════╗
║     👑 <b>ADMIN PANEL</b> 👑     ║
╚═══════════════════════════╝

<b>📊 Bot Statistics:</b>

👥 Total Users: {total_users}
📥 Total Downloads: {total_downloads}
📈 Avg Downloads/User: {total_downloads/total_users if total_users > 0 else 0:.1f}

<b>🔧 System Info:</b>
📁 Data File: <code>{DATA_FILE}</code>
💾 Download Dir: <code>{DOWNLOAD_DIR}</code>
🤖 Bot Running: ✅ Active

<b>📋 Recent Activity:</b>
{get_recent_activity(data)}"""
    
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("📊 Full Stats", callback_data="admin_stats"),
        types.InlineKeyboardButton("👥 User List", callback_data="admin_users")
    )
    
    bot.reply_to(message, admin_text, parse_mode='HTML', reply_markup=markup)

def get_bot_stats():
    """Get bot statistics summary"""
    try:
        data = load_data()
        total_users = len(data)
        total_downloads = sum(user.get('total_downloads', 0) for user in data.values())
        return f"👥 {total_users} users | 📥 {total_downloads} downloads"
    except:
        return "Stats unavailable"

def get_recent_activity(data, limit=5):
    """Get recent user activity"""
    try:
        recent = sorted(
            [(k, v) for k, v in data.items() if v.get('last_download_timestamp')],
            key=lambda x: x[1].get('last_download_timestamp', ''),
            reverse=True
        )[:limit]
        
        if not recent:
            return "<i>No activity yet</i>"
        
        activity = []
        for user_id, info in recent:
            username = info.get('username', 'unknown')
            downloads = info.get('total_downloads', 0)
            activity.append(f"• @{username}: {downloads} downloads")
        
        return "\n".join(activity)
    except:
        return "<i>Error loading activity</i>"

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    """Handle inline button callbacks"""
    try:
        if call.data == "start":
            user_name = call.from_user.first_name or "there"
            
            welcome_text = f"""╔═══════════════════════════╗
║   🎬 <b>MEDIA DOWNLOADER</b> 🎬   ║
╚═══════════════════════════╝

👋 Welcome <b>{user_name}</b>!

I can download media from popular platforms and send it directly to you!

<b>🌟 Supported Platforms:</b>
┣ 📺 YouTube (Videos & Shorts)
┣ 📸 Instagram (Public Posts & Reels)
┗ 📘 Facebook (Public Videos)

<b>✨ Features:</b>
• ⚡ Lightning fast downloads
• 🎯 Best quality available
• 🗜️ Auto-compression for large files
• 📊 Track your download stats
• 🔒 Secure & private

<b>🚀 How to use:</b>
Just send me any public media URL and I'll handle the rest!

<i>Note: Private or restricted content cannot be downloaded.</i>"""
            
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("📊 My Stats", callback_data="stats"),
                types.InlineKeyboardButton("❓ Help", callback_data="help"),
                types.InlineKeyboardButton("ℹ️ About", callback_data="about"),
                types.InlineKeyboardButton("💡 Tips", callback_data="tips")
            )
            
            bot.edit_message_text(welcome_text, call.message.chat.id, call.message.message_id, 
                                parse_mode='HTML', reply_markup=markup)
        
        elif call.data == "stats":
            user_id = call.from_user.id
            data = load_data()
            user_key = str(user_id)
            
            if user_key in data:
                stats = data[user_key]
                total = stats.get('total_downloads', 0)
                last_dl = stats.get('last_download_timestamp', 'Never')
                
                if last_dl != 'Never':
                    try:
                        dt = datetime.fromisoformat(last_dl)
                        last_dl = dt.strftime('%d %b %Y, %I:%M %p')
                    except:
                        pass
                
                stats_text = f"""╔══════════════════════════╗
║      📊 <b>YOUR STATISTICS</b>      ║
╚══════════════════════════╝

👤 <b>User:</b> @{stats.get('username', 'N/A')}
🆔 <b>User ID:</b> <code>{user_id}</code>

📥 <b>Total Downloads:</b> {total}
🕐 <b>Last Download:</b> {last_dl}

{'🏆 Keep it up!' if total > 10 else '🌟 Start downloading more!'}"""
            else:
                stats_text = f"""╔══════════════════════════╗
║      📊 <b>YOUR STATISTICS</b>      ║
╚══════════════════════════╝

👋 <b>Welcome!</b>

You haven't downloaded anything yet.
Send me a URL to get started!

🎯 Supported platforms:
• YouTube
• Instagram  
• Facebook"""
            
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
            
            bot.edit_message_text(stats_text, call.message.chat.id, call.message.message_id,
                                parse_mode='HTML', reply_markup=markup)
        
        elif call.data == "help":
            help_text = """╔═══════════════════════════╗
║        ❓ <b>HOW TO USE</b>        ║
╚═══════════════════════════╝

<b>Step 1:</b> 📋 Copy a public media URL
<b>Step 2:</b> 📨 Send it to me
<b>Step 3:</b> ⏳ Wait for processing
<b>Step 4:</b> 📥 Receive your media!

<b>🎯 Supported URLs:</b>

<b>YouTube:</b>
• youtube.com/watch?v=...
• youtu.be/...
• youtube.com/shorts/...

<b>Instagram:</b>
• instagram.com/p/...
• instagram.com/reel/...

<b>Facebook:</b>
• facebook.com/watch/...
• fb.watch/...

<b>⚠️ Important Notes:</b>
• Only PUBLIC content works
• Private accounts are not supported
• Max file size: 700MB (auto-compressed if larger)
• Quality: Best available

<b>🔧 Commands:</b>
/start - Start the bot
/help - Show this help
/stats - View your statistics
/about - About this bot

<i>Having issues? Make sure the URL is public and correctly formatted.</i>"""
            
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
            
            bot.edit_message_text(help_text, call.message.chat.id, call.message.message_id,
                                parse_mode='HTML', reply_markup=markup)
        
        elif call.data == "about":
            about_text = f"""╔═══════════════════════════╗
║      ℹ️ <b>ABOUT THIS BOT</b>      ║
╚═══════════════════════════╝

<b>🤖 Media Downloader Bot</b>
<i>Version 2.0 - Enhanced Edition</i>

<b>🎯 Purpose:</b>
Download public media content from popular social platforms quickly and easily.

<b>💎 Features:</b>
• ⚡ Fast & reliable downloads
• 🎨 Beautiful user interface
• 📊 Personal statistics tracking
• 🗜️ Automatic file compression
• 🔒 Privacy-focused (no data sharing)

<b>⚙️ Technology Stack:</b>
• Python 3.10+
• yt-dlp (Media extraction)
• pyTelegramBotAPI (Bot framework)
• Running on Ubuntu 22.04

<b>📊 Bot Statistics:</b>
{get_bot_stats()}

<b>👨‍💻 Developer:</b> @soulcracks_owner
<b>📅 Last Updated:</b> December 2025

<i>Made with ❤️ for seamless media downloads</i>"""
            
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
            
            bot.edit_message_text(about_text, call.message.chat.id, call.message.message_id,
                                parse_mode='HTML', reply_markup=markup)
        
        elif call.data == "tips":
            tips_text = """╔═══════════════════════════╗
║       💡 <b>USEFUL TIPS</b>        ║
╚═══════════════════════════╝

<b>✅ Do's:</b>
• ✓ Use public content URLs only
• ✓ Copy complete URLs with https://
• ✓ Check if content is publicly accessible
• ✓ Wait for the download to complete
• ✓ Use /stats to track your activity

<b>❌ Don'ts:</b>
• ✗ Don't send private account links
• ✗ Don't send shortened URLs (expand them first)
• ✗ Don't send copyrighted content
• ✗ Don't spam multiple URLs at once

<b>🚀 Pro Tips:</b>
• Videos are automatically compressed if too large
• Audio files are sent as audio messages
• Statistics are saved automatically
• Bot works 24/7 for you

<b>⚡ Speed Tips:</b>
• YouTube shorts download faster than full videos
• Instagram reels are quicker than posts with multiple media
• Smaller videos process faster

<b>🔧 Troubleshooting:</b>
If download fails:
1. Check if URL is correct and public
2. Try again after a few seconds
3. Make sure content still exists
4. Contact admin if issue persists

<i>Enjoy using the bot! 🎉</i>"""
            
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back to Menu", callback_data="start"))
            
            bot.edit_message_text(tips_text, call.message.chat.id, call.message.message_id,
                                parse_mode='HTML', reply_markup=markup)
        
        elif call.data == "admin_stats" and call.from_user.id == ADMIN_ID:
            data = load_data()
            
            stats_details = []
            for user_id, info in sorted(data.items(), key=lambda x: x[1].get('total_downloads', 0), reverse=True)[:10]:
                username = info.get('username', 'unknown')
                downloads = info.get('total_downloads', 0)
                stats_details.append(f"• @{username}: {downloads} downloads")
            
            admin_text = f"""╔═══════════════════════════╗
║   👑 <b>TOP USERS</b> 👑   ║
╚═══════════════════════════╝

<b>📊 Top 10 Users by Downloads:</b>

{chr(10).join(stats_details) if stats_details else '<i>No users yet</i>'}

<b>Total Users:</b> {len(data)}
<b>Total Downloads:</b> {sum(user.get('total_downloads', 0) for user in data.values())}"""
            
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back", callback_data="start"))
            
            bot.edit_message_text(admin_text, call.message.chat.id, call.message.message_id,
                                parse_mode='HTML', reply_markup=markup)
        
        elif call.data == "admin_users" and call.from_user.id == ADMIN_ID:
            data = load_data()
            
            recent_users = sorted(
                [(k, v) for k, v in data.items()],
                key=lambda x: x[1].get('last_download_timestamp', ''),
                reverse=True
            )[:10]
            
            user_list = []
            for user_id, info in recent_users:
                username = info.get('username', 'unknown')
                downloads = info.get('total_downloads', 0)
                user_list.append(f"• @{username} (ID: {user_id})\n  └ {downloads} downloads")
            
            admin_text = f"""╔═══════════════════════════╗
║   👑 <b>RECENT USERS</b> 👑   ║
╚═══════════════════════════╝

<b>📋 Last 10 Active Users:</b>

{chr(10).join(user_list) if user_list else '<i>No users yet</i>'}"""
            
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back", callback_data="start"))
            
            bot.edit_message_text(admin_text, call.message.chat.id, call.message.message_id,
                                parse_mode='HTML', reply_markup=markup)
        
        bot.answer_callback_query(call.id)
        
    except Exception as e:
        logger.error(f"Callback error: {e}")
        bot.answer_callback_query(call.id, "❌ An error occurred")

@bot.message_handler(func=lambda message: True)
def handle_url(message):
    """Handle URL messages"""
    user_id = message.from_user.id
    username = message.from_user.username or "unknown"
    url = message.text.strip()
    
    # Basic URL validation
    if not url.startswith(('http://', 'https://')):
        error_msg = """❌ <b>Invalid URL Format</b>

Please send a valid URL starting with:
• <code>http://</code> or <code>https://</code>

<b>Example:</b>
<code>https://youtube.com/watch?v=...</code>"""
        
        bot.reply_to(message, error_msg, parse_mode='HTML')
        return
    
    # Check if URL is public
    if not is_url_public(url):
        error_msg = """🔒 <b>Private Content Detected</b>

This appears to be a private or restricted link.

<b>I can only download:</b>
✅ Public YouTube videos
✅ Public Instagram posts/reels
✅ Public Facebook videos

<i>Please send a public media URL.</i>"""
        
        bot.reply_to(message, error_msg, parse_mode='HTML')
        return
    
    # Send processing message with animation
    status_msg = bot.reply_to(message, 
        "╔═══════════════════════╗\n"
        "║  ⏳ <b>PROCESSING</b> ⏳  ║\n"
        "╚═══════════════════════╝\n\n"
        "🔄 Analyzing your URL...",
        parse_mode='HTML')
    
    try:
        # Download media
        bot.edit_message_text(
            "╔═══════════════════════╗\n"
            "║  📥 <b>DOWNLOADING</b> 📥  ║\n"
            "╚═══════════════════════╝\n\n"
            "⚡ Fetching media from server...\n"
            "⏳ This may take a moment...",
            status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
        
        filepath, title = download_media(url, user_id)
        
        if not os.path.exists(filepath):
            bot.edit_message_text(
                "❌ <b>Download Failed</b>\n\n"
                "Could not download the media.\n\n"
                "<b>Possible reasons:</b>\n"
                "• Invalid or broken URL\n"
                "• Content no longer available\n"
                "• Private or restricted access\n\n"
                "<i>Please check the URL and try again.</i>",
                status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
            return
        
        # Check file size
        file_size = get_file_size(filepath)
        file_size_mb = file_size / (1024 * 1024)
        logger.info(f"Downloaded file size: {file_size_mb:.2f} MB")
        
        if file_size > MAX_FILE_SIZE:
            bot.edit_message_text(
                "╔═══════════════════════╗\n"
                "║  🗜️ <b>COMPRESSING</b> 🗜️  ║\n"
                "╚═══════════════════════╝\n\n"
                f"📦 File size: <b>{file_size_mb:.1f} MB</b>\n"
                "⚙️ Compressing to meet Telegram's 700MB limit...\n"
                "⏳ Please wait...",
                status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
            
            compressed_path = filepath.rsplit('.', 1)[0] + '_compressed.mp4'
            if compress_video(filepath, compressed_path):
                cleanup_file(filepath)
                filepath = compressed_path
                file_size = get_file_size(filepath)
                file_size_mb = file_size / (1024 * 1024)
                
                if file_size > MAX_FILE_SIZE:
                    bot.edit_message_text(
                        "❌ <b>File Too Large</b>\n\n"
                        f"📦 Compressed size: <b>{file_size_mb:.1f} MB</b>\n"
                        f"⚠️ Telegram limit: <b>700 MB</b>\n\n"
                        "Even after compression, the file exceeds Telegram's limit.\n\n"
                        "<i>Try a shorter video or different content.</i>",
                        status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
                    cleanup_file(filepath)
                    return
            else:
                bot.edit_message_text(
                    "❌ <b>Compression Failed</b>\n\n"
                    f"📦 Original size: <b>{file_size_mb:.1f} MB</b>\n"
                    f"⚠️ Telegram limit: <b>700 MB</b>\n\n"
                    "Could not compress the file to acceptable size.\n\n"
                    "<i>Please try a smaller or shorter video.</i>",
                    status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
                cleanup_file(filepath)
                return
        
        # Send media
        bot.edit_message_text(
            "╔═══════════════════════╗\n"
            "║  📤 <b>UPLOADING</b> 📤  ║\n"
            "╚═══════════════════════╝\n\n"
            f"📊 Size: <b>{file_size_mb:.1f} MB</b>\n"
            "☁️ Uploading to Telegram...\n"
            "⏳ Almost done...",
            status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
        
        with open(filepath, 'rb') as media_file:
            caption = f"🎬 <b>{title[:100]}</b>\n\n📊 Size: {file_size_mb:.1f} MB\n✨ Downloaded via Media Downloader Bot"
            
            if filepath.endswith(('.mp4', '.avi', '.mov', '.mkv', '.webm')):
                bot.send_video(message.chat.id, media_file, caption=caption, parse_mode='HTML')
            elif filepath.endswith(('.mp3', '.m4a', '.wav', '.ogg')):
                bot.send_audio(message.chat.id, media_file, caption=caption, parse_mode='HTML')
            else:
                bot.send_document(message.chat.id, media_file, caption=caption, parse_mode='HTML')
        
        # Update stats
        total = update_user_stats(user_id, username)
        
        # Delete status message
        bot.delete_message(status_msg.chat.id, status_msg.message_id)
        
        # Send success message with stats
        success_markup = types.InlineKeyboardMarkup()
        success_markup.add(
            types.InlineKeyboardButton("📊 View Stats", callback_data="stats"),
            types.InlineKeyboardButton("❓ Help", callback_data="help")
        )
        
        success_text = f"""╔═══════════════════════╗
║  ✅ <b>DOWNLOAD COMPLETE!</b> ✅  ║
╚═══════════════════════╝

🎉 Media sent successfully!
📥 Your total downloads: <b>{total}</b>

<i>Send another URL to download more!</i>"""
        
        bot.send_message(message.chat.id, success_text, parse_mode='HTML', reply_markup=success_markup)
        
        # Cleanup
        cleanup_file(filepath)
        
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        if 'private' in error_msg.lower() or 'login' in error_msg.lower():
            bot.edit_message_text(
                "🔒 <b>Private Content</b>\n\n"
                "This content is private or requires login.\n\n"
                "<b>I can only download:</b>\n"
                "✅ Public content\n"
                "❌ Private accounts\n"
                "❌ Login-required content\n\n"
                "<i>Please send a public media URL.</i>",
                status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
        else:
            bot.edit_message_text(
                "❌ <b>Download Error</b>\n\n"
                "Failed to download the media.\n\n"
                f"<b>Error:</b> <code>{error_msg[:150]}</code>\n\n"
                "<b>Tips:</b>\n"
                "• Check if URL is correct\n"
                "• Ensure content is public\n"
                "• Try again in a moment\n\n"
                "<i>If issue persists, the content may not be supported.</i>",
                status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
        logger.error(f"Download error: {e}")
    except Exception as e:
        bot.edit_message_text(
            "⚠️ <b>Unexpected Error</b>\n\n"
            "An unexpected error occurred while processing your request.\n\n"
            "<b>What to do:</b>\n"
            "• Try again in a moment\n"
            "• Check your URL format\n"
            "• Contact admin if issue persists\n\n"
            "<i>Error logged for review.</i>",
            status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
        logger.error(f"Unexpected error: {e}")
    finally:
        # Cleanup any leftover files
        try:
            for file in os.listdir(DOWNLOAD_DIR):
                if file.startswith(f"{user_id}_"):
                    cleanup_file(os.path.join(DOWNLOAD_DIR, file))
        except Exception as e:
            logger.error(f"Cleanup error: {e}")

def main():
    """Main function to start the bot"""
    logger.info("="*50)
    logger.info("Media Downloader Bot Starting...")
    logger.info(f"Data file location: {DATA_FILE}")
    logger.info(f"Download directory: {DOWNLOAD_DIR}")
    logger.info("="*50)
    
    # Initialize data file
    init_data_file()
    
    # Start polling
    logger.info("Bot is running. Press Ctrl+C to stop.")
    try:
        bot.infinity_polling(timeout=60, long_polling_timeout=60)
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Bot error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
