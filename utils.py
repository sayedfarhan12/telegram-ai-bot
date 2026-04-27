import os

# Configure ffmpeg path - try local first, then system
def get_ffmpeg_path():
    """Get FFmpeg path from local folder or system"""
    exe_dir = os.path.dirname(os.path.abspath(__file__))
    local_ffmpeg = os.path.join(exe_dir, 'ffmpeg', 'bin', 'ffmpeg.exe')
    
    # Check if running from PyInstaller exe
    if hasattr(os.sys, 'frozen'):
        exe_dir = os.sys._MEIPASS
        local_ffmpeg = os.path.join(exe_dir, 'ffmpeg', 'bin', 'ffmpeg.exe')
    
    if os.path.exists(local_ffmpeg):
        return local_ffmpeg
    
    # Try the original path or system FFmpeg
    original = r"C:\ffmpeg-2026-04-19-git-de18feb0f0-essentials_build\bin\ffmpeg.exe"
    if os.path.exists(original):
        return original
    
    return 'ffmpeg'  # Fall back to system PATH

ffmpeg_path = get_ffmpeg_path()
os.environ["FFMPEG_BINARY"] = ffmpeg_path
os.environ["PATH"] = f"{os.path.dirname(ffmpeg_path)};{os.environ.get('PATH', '')}"

from pydub import AudioSegment
AudioSegment.converter = ffmpeg_path

def convert_ogg_to_wav(ogg_path, wav_path):
    """
    Convert OGG file to WAV format.
    """
    audio = AudioSegment.from_ogg(ogg_path)
    audio.export(wav_path, format="wav")

def cleanup_temp_files(*file_paths):
    """
    Remove temporary files.
    """
    for path in file_paths:
        if os.path.exists(path):
            os.remove(path)