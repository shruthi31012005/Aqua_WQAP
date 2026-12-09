# src/utils/time_utils.py

def format_duration(seconds):
    """
    Formats a duration in seconds into a user-friendly string.
    For durations < 1 hour: MM:SS
    For durations >= 1 hour: HH:MM:SS
    """
    if seconds is None:
        return "00:00"
    
    try:
        seconds_val = int(round(float(seconds)))
    except (ValueError, TypeError):
        return str(seconds)
        
    if seconds_val < 0:
        seconds_val = 0
        
    if seconds_val < 3600:
        mins, secs = divmod(seconds_val, 60)
        return f"{mins:02d}:{secs:02d}"
    else:
        hours, remainder = divmod(seconds_val, 3600)
        mins, secs = divmod(remainder, 60)
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
