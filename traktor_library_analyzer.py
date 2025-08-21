#!/usr/bin/env python3
"""
Traktor Library Analyzer
Parses Traktor NML files and generates comprehensive HTML reports with library statistics.
"""

import xml.etree.ElementTree as ET
import os
import sys
from collections import defaultdict, Counter
from datetime import datetime
import math
import re
import json

class TraktorLibraryAnalyzer:
    def __init__(self, nml_file):
        self.nml_file = nml_file
        self.tracks = []
        self.stats = {}
        
    def parse_nml(self):
        """Parse the NML file and extract track information."""
        try:
            tree = ET.parse(self.nml_file)
            root = tree.getroot()
            
            # Find only ENTRY elements under the COLLECTION node (ignore playlist/history entries)
            collection = root.find('COLLECTION')
            if collection is None:
                entries = root.findall('./COLLECTION/ENTRY')
            else:
                entries = collection.findall('ENTRY')

            for entry in entries:
                track = self._parse_track_entry(entry)
                if track:
                    self.tracks.append(track)
                    
            print(f"Successfully parsed {len(self.tracks)} tracks from {self.nml_file}")
            
        except ET.ParseError as e:
            print(f"Error parsing NML file: {e}")
            sys.exit(1)
        except FileNotFoundError:
            print(f"File not found: {self.nml_file}")
            sys.exit(1)
    
    def _parse_track_entry(self, entry):
        """Parse individual track entry."""
        track = {}
        
        # Basic track info from ENTRY attributes
        track['title'] = entry.get('TITLE', 'Unknown')
        track['artist'] = entry.get('ARTIST', 'Unknown')
        track['album'] = entry.get('ALBUM', 'Unknown')
        
        # Audio info from ENTRY attributes - but BPM might be in TEMPO element
        track['bpm'] = float(entry.get('BPM', 0))
        
        # Check TEMPO element for BPM if not found in ENTRY
        if track['bpm'] == 0:
            tempo = entry.find('TEMPO')
            if tempo is not None:
                track['bpm'] = float(tempo.get('BPM', 0))
        

        
        # File info
        location = entry.find('LOCATION')
        if location is not None:
            track['file'] = location.get('FILE', '')
            track['volume'] = location.get('VOLUME', '')
            track['dir'] = location.get('DIR', '')
        
        # Audio properties and metadata from INFO element
        info = entry.find('INFO')
        if info is not None:
            # Genre and other metadata are in the INFO element
            track['genre'] = info.get('GENRE', 'Unknown')
            track['label'] = info.get('LABEL', '')
            track['ranking'] = int(info.get('RANKING', 0))
            
            # Duration and filesize are also in INFO element
            track['playtime'] = int(info.get('PLAYTIME', 0))
            track['filesize'] = int(info.get('FILESIZE', 0))
            
            # Audio quality info
            track['bitrate'] = int(info.get('BITRATE', 0))
            track['samplerate'] = int(info.get('SAMPLERATE', 0))
            track['channels'] = int(info.get('CHANNELS', 0))
            
            # Key parsing - use MUSICAL_KEY element exclusively (Traktor's authoritative key detection)
            musical_key = entry.find('MUSICAL_KEY')
            if musical_key is not None:
                key_value = musical_key.get('VALUE', '')
                if key_value:
                    try:
                        key_int = int(key_value)
                        if key_int >= 0 and key_int <= 23:
                            track['key'] = self.get_musical_key_name(key_int)
                        else:
                            # Invalid key value from Traktor
                            track['key'] = 'Unknown Key'
                    except (ValueError, TypeError):
                        track['key'] = 'Unknown Key'
                else:
                    track['key'] = 'Unknown Key'
            else:
                # No MUSICAL_KEY element - will be handled in fallback section below
                track['key'] = 'Unknown Key'
            
            # Import date is also in INFO element
            track['import_date'] = info.get('IMPORT_DATE', '')
        else:
            # Fallback if no INFO element found
            track['genre'] = 'Unknown'
            track['label'] = ''
            track['ranking'] = 0
            track['playtime'] = 0
            track['filesize'] = 0
            track['bitrate'] = 0
            track['samplerate'] = 0
            track['channels'] = 0
            # Fallback methods for key if no INFO element - use MUSICAL_KEY exclusively
            musical_key = entry.find('MUSICAL_KEY')
            if musical_key is not None:
                key_value = musical_key.get('VALUE', '')
                if key_value:
                    try:
                        key_int = int(key_value)
                        if key_int >= 0 and key_int <= 23:
                            track['key'] = self.get_musical_key_name(key_int)
                        else:
                            # Invalid key value from Traktor
                            track['key'] = 'Unknown Key'
                    except (ValueError, TypeError):
                        track['key'] = 'Unknown Key'
                else:
                    track['key'] = 'Unknown Key'
            else:
                # Final fallback to ENTRY KEY attribute only if no MUSICAL_KEY element at all
                track['key'] = self.get_key_name(int(entry.get('KEY', 25)))
        
        # Cue points (include all cues, including AutoGrid for alignment analysis)
        track['cues'] = []
        for cue in entry.findall('CUE_V2'):
            cue_type = int(cue.get('TYPE', 0))
                
            cue_info = {
                'name': cue.get('NAME', ''),
                'type': cue_type,
                'start': float(cue.get('START', 0)),
                'len': float(cue.get('LEN', 0)),
                'hotcue': int(cue.get('HOTCUE', -1))
            }
            
            # Add BPM from AutoGrid cues  
            if cue_type == 4:
                grid = cue.find('GRID')
                if grid is not None:
                    cue_info['bpm'] = float(grid.get('BPM', 0))
            
            track['cues'].append(cue_info)
        
        return track
    
    def calculate_statistics(self):
        """Calculate comprehensive library statistics."""
        if not self.tracks:
            print("No tracks to analyze.")
            return
        
        stats = {}
        
        # Basic counts
        stats['total_tracks'] = len(self.tracks)
        
        # Genre analysis
        genres = [track.get('genre', 'Unknown') for track in self.tracks]
        stats['genre_counts'] = Counter(genres)
        stats['unique_genres'] = len(set(genres))
        stats['tracks_with_genre'] = len([g for g in genres if g != 'Unknown'])
        
        # Artist analysis - split comma-separated artists
        all_artists = []
        for track in self.tracks:
            artist_string = track.get('artist', 'Unknown')
            if artist_string and artist_string != 'Unknown':
                # Split on commas and clean up whitespace
                track_artists = [artist.strip() for artist in artist_string.split(',') if artist.strip()]
                all_artists.extend(track_artists)
            else:
                all_artists.append('Unknown')
        
        stats['artist_counts'] = Counter(all_artists)
        stats['unique_artists'] = len(set(all_artists))
        
        # Key analysis
        keys = [track.get('key', '') for track in self.tracks]
        stats['key_counts'] = Counter([k for k in keys if k])
        
        # BPM analysis
        bpms = [track.get('bpm', 0) for track in self.tracks if track.get('bpm', 0) > 0]
        if bpms:
            stats['avg_bpm'] = sum(bpms) / len(bpms)
            stats['min_bpm'] = min(bpms)
            stats['max_bpm'] = max(bpms)
        
        # Duration analysis  
        durations = [track.get('playtime', 0) for track in self.tracks]
        stats['total_duration'] = sum(durations)
        if durations:
            stats['avg_duration'] = stats['total_duration'] / len(durations)
        
        # File size analysis
        filesizes = [track.get('filesize', 0) for track in self.tracks]
        stats['total_filesize'] = sum(filesizes)
        if filesizes:
            stats['avg_filesize'] = stats['total_filesize'] / len(filesizes)
        
        # Bitrate analysis
        bitrates = [track.get('bitrate', 0) for track in self.tracks if track.get('bitrate', 0) > 0]
        if bitrates:
            stats['avg_bitrate'] = sum(bitrates) / len(bitrates)
        
        # Cue point analysis
        all_cues = []
        tracks_with_cues = 0
        for track in self.tracks:
            track_cues = track.get('cues', [])
            all_cues.extend(track_cues)
            if len(track_cues) > 0:
                tracks_with_cues += 1
        stats['total_cues'] = len(all_cues)
        stats['tracks_with_cues'] = tracks_with_cues
        
        # Label analysis
        labels = [track.get('label', '') for track in self.tracks]
        stats['label_counts'] = Counter([l for l in labels if l])
        
        self.stats = stats
        print(f"Calculated statistics for {stats['total_tracks']} tracks")
    
    def format_duration(self, seconds):
        """Format duration in seconds to human readable format."""
        if seconds < 60:
            return f"{seconds}s"
        elif seconds < 3600:
            minutes = seconds // 60
            remaining_seconds = seconds % 60
            return f"{minutes}m {remaining_seconds}s"
        else:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours}h {minutes}m"
    
    def format_filesize(self, bytes):
        """Format file size in bytes to human readable format."""
        if bytes < 1024:
            return f"{bytes} B"
        elif bytes < 1024**2:
            return f"{bytes/1024:.1f} KB"
        elif bytes < 1024**3:
            return f"{bytes/1024**2:.1f} MB"
        else:
            return f"{bytes/1024**3:.1f} GB"
    
    def get_camelot_key(self, key_text):
        """Convert musical key to Camelot wheel notation."""
        camelot_map = {
            'C': '8B', 'Cm': '5A', 'C#': '3B', 'C#m': '12A', 'D': '10B', 'Dm': '7A',
            'D#': '5B', 'D#m': '2A', 'E': '12B', 'Em': '9A', 'F': '7B', 'Fm': '4A', 
            'F#': '2B', 'F#m': '11A', 'G': '9B', 'Gm': '6A', 'G#': '4B', 'G#m': '1A',
            'A': '11B', 'Am': '8A', 'A#': '6B', 'A#m': '3A', 'B': '1B', 'Bm': '10A'
        }
        return camelot_map.get(key_text, key_text)
    
    def get_open_key(self, key_text):
        """Convert musical key to Open Key notation.""" 
        open_key_map = {
            # Standard short formats
            'C': '1d', 'Cm': '1m', 'C#': '8d', 'C#m': '8m', 'D': '3d', 'Dm': '3m',
            'D#': '10d', 'D#m': '10m', 'E': '5d', 'Em': '5m', 'F': '12d', 'Fm': '12m',
            'F#': '7d', 'F#m': '7m', 'G': '2d', 'Gm': '2m', 'G#': '9d', 'G#m': '9m',
            'A': '4d', 'Am': '4m', 'A#': '11d', 'A#m': '11m', 'B': '6d', 'Bm': '6m',
            
            # Extended formats with "maj" suffix
            'Cmaj': '1d', 'Dbmaj': '8d', 'Dmaj': '3d', 'Ebmaj': '10d', 'Emaj': '5d', 'Fmaj': '12d',
            'Gbmaj': '7d', 'Gmaj': '2d', 'Abmaj': '9d', 'Amaj': '4d', 'Bbmaj': '11d', 'Bmaj': '6d',
            
            # Extended formats with "min" suffix  
            'Cmin': '1m', 'Dbmin': '8m', 'Dmin': '3m', 'Ebmin': '10m', 'Emin': '5m', 'Fmin': '12m',
            'Gbmin': '7m', 'Gmin': '2m', 'Abmin': '9m', 'Amin': '4m', 'Bbmin': '11m', 'Bmin': '6m',
            
            # Additional enharmonic equivalents (flats without maj/min)
            'Db': '8d', 'Eb': '10d', 'Gb': '7d', 'Ab': '9d', 'Bb': '11d'
        }
        return open_key_map.get(key_text, key_text)
    
    def parse_traktor_key(self, key_text):
        """Parse Traktor's text key format (e.g., '8d', '6m') to readable format."""
        if not key_text or key_text == '':
            return 'Unknown Key'
        
        # Clean up the key text
        key_text = key_text.strip()
        
        if len(key_text) >= 2:
            try:
                # Extract number and mode (last character)
                if key_text[-1] in ['d', 'm']:
                    number_part = key_text[:-1]
                    mode = key_text[-1]
                    
                    # Convert to readable musical key format (Open Key notation mapping)
                    key_map = {
                        '1': 'C', '2': 'G', '3': 'D', '4': 'A', '5': 'E', '6': 'B',
                        '7': 'F#', '8': 'C#', '9': 'G#', '10': 'D#', '11': 'A#', '12': 'F'
                    }
                    
                    key_name = key_map.get(number_part, number_part)
                    
                    if mode == 'd':
                        # Major key (d = dur in German)
                        return key_name
                    else:
                        # Minor key (m = moll in German)
                        return f"{key_name}m"  
                else:
                    # Just return the key text as is if format is unexpected
                    return key_text
            except:
                return key_text
        
        return key_text or 'Unknown Key'
    
    def get_key_name(self, key_value):
        """Convert Traktor key value to musical key name (1-based indexing for legacy support)."""
        key_names = {
            1: "C", 2: "C#", 3: "D", 4: "D#", 5: "E", 6: "F", 
            7: "F#", 8: "G", 9: "G#", 10: "A", 11: "A#", 12: "B",
            13: "Cm", 14: "C#m", 15: "Dm", 16: "D#m", 17: "Em", 18: "Fm",
            19: "F#m", 20: "Gm", 21: "G#m", 22: "Am", 23: "A#m", 24: "Bm"
        }
        return key_names.get(key_value, f"Key {key_value}")
    
    def get_musical_key_name(self, key_value):
        """Convert MUSICAL_KEY value to musical key name (0-based indexing)."""
        # MUSICAL_KEY uses 0-based indexing: 0=C, 1=C#, etc.
        key_names = {
            0: "C", 1: "C#", 2: "D", 3: "D#", 4: "E", 5: "F", 
            6: "F#", 7: "G", 8: "G#", 9: "A", 10: "A#", 11: "B",
            12: "Cm", 13: "C#m", 14: "Dm", 15: "D#m", 16: "Em", 17: "Fm",
            18: "F#m", 19: "Gm", 20: "G#m", 21: "Am", 22: "A#m", 23: "Bm"
        }
        return key_names.get(key_value, f"Key {key_value}")
    
    def generate_html_report(self, output_file):
        """Generate an enhanced interactive HTML report using external template."""
        if not self.stats:
            print("No statistics available. Run calculate_statistics() first.")
            return
        
        # Read the template file
        template_path = os.path.join(os.path.dirname(__file__), 'template.html')
        if not os.path.exists(template_path):
            print(f"Template file not found: {template_path}")
            return
            
        with open(template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()
        

        
        # Calculate totals for template
        total_duration = sum(track.get('playtime', 0) for track in self.tracks)
        total_size = sum(track.get('filesize', 0) for track in self.tracks)
        
        # Prepare chart data
        tracks_for_js = []
        for track in self.tracks:
            # Generate track details
            details = []
            if track.get('label'):
                details.append(f"Label: {track.get('label')}")
            if track.get('ranking', 0) > 0:
                stars = "★" * (track.get('ranking', 0) // 51)  # Convert 0-255 to 0-5 stars
                if stars:
                    details.append(f"Rating: {stars}")
            
            # Generate track issues
            issues = []
            if track.get('genre', 'Unknown') == 'Unknown':
                issues.append("Missing genre")
            if track.get('bitrate', 0) < 320000 and track.get('bitrate', 0) > 0:
                issues.append("Low quality")
            if track.get('key', '') in ['Unknown Key', '']:
                issues.append("Missing key")
            # Count only regular cues (not AutoGrid) for display
            regular_cues = len([c for c in track.get('cues', []) if c.get('type') != 4])
            if regular_cues <= 2:
                issues.append("Few cue points")
            
            # Convert key to Open Key format for track browser display
            standard_key = track.get('key', 'Unknown Key')
            open_key = self.get_open_key(standard_key) if standard_key != 'Unknown Key' else 'Unknown Key'
            
            tracks_for_js.append({
                'title': track.get('title', 'Unknown'),
                'artist': track.get('artist', 'Unknown'),
                'genre': track.get('genre', 'Unknown'),
                'bpm': track.get('bpm', 0),
                'key': open_key,
                'duration': track.get('playtime', 0),
                'bitrate': track.get('bitrate', 0),
                'cues': regular_cues,  # Only count regular cues
                'import_date': track.get('import_date', ''),
                'details': ' • '.join(details) if details else '',
                'issues': ' • '.join(issues) if issues else '',
                'needs_cue_alignment': self._track_needs_cue_alignment(track)
            })
        
        # Generate chart data
        genre_chart_data = self._get_genre_data()
        bpm_chart_data = self._get_bpm_data()
        key_chart_data = self._get_key_data() 
        quality_chart_data = self._get_quality_data()
        artist_chart_data = self._get_artist_data()
        label_chart_data = self._get_label_data()
        duration_chart_data = self._get_duration_data()
        timeline_chart_data = self._get_timeline_data()
        key_analysis = self._analyze_key_distribution()
        
        # Calculate insight metrics for template
        missing_genre_count = len([t for t in self.tracks if t.get('genre', 'Unknown') == 'Unknown'])
        low_quality_count = len([t for t in self.tracks if t.get('bitrate', 0) < 320000 and t.get('bitrate', 0) > 0])
        well_cued_count = len([t for t in self.tracks if len([c for c in t.get('cues', []) if c.get('type') != 4]) >= 6])
        poorly_cued_count = len([t for t in self.tracks if len([c for c in t.get('cues', []) if c.get('type') != 4]) <= 2])
        missing_keys_count = len([t for t in self.tracks if t.get('key', 'Unknown Key') in ['Unknown Key', '']])
        misaligned_cues_count = len([t for t in self.tracks if self._track_needs_cue_alignment(t)])
        
        # Generate comprehensive dynamic insights
        dynamic_insights = self._generate_comprehensive_insights()
        
        # Prepare template variables for integrated template
        template_vars = {
            'datetime_str': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_tracks': len(self.tracks),
            'total_duration_hours': int(total_duration // 3600),
            'total_duration_minutes': int((total_duration % 3600) // 60),
            'total_size_gb': f"{total_size / (1024**3):.1f}",
            'tracks_json': json.dumps(tracks_for_js),
            'genre_data': json.dumps(genre_chart_data),
            'bpm_data': json.dumps(bpm_chart_data),
            'key_data': json.dumps(key_chart_data),
            'quality_data': json.dumps(quality_chart_data),
            'artist_data': json.dumps(artist_chart_data),
            'label_data': json.dumps(label_chart_data),
            'duration_data': json.dumps(duration_chart_data),
            'timeline_data': json.dumps(timeline_chart_data),
            'key_analysis': key_analysis,
            'key_options': self._generate_key_options(),
            'missing_genre_count': missing_genre_count,
            'low_quality_count': low_quality_count,
            'well_cued_count': well_cued_count,
            'poorly_cued_count': poorly_cued_count,
            'missing_keys_count': missing_keys_count,
            'misaligned_cues_count': misaligned_cues_count,
            'dynamic_insights': dynamic_insights
        }
        
        # Replace placeholders in template
        html_content = template_content.format(**template_vars)
        
        # Write the final HTML file
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"HTML report generated successfully: {output_file}")
    
    def _generate_genre_options(self):
        """Generate HTML options for genre filter."""
        genres = sorted(set(track.get('genre', 'Unknown') for track in self.tracks))
        options = []
        for genre in genres:
            if genre != 'Unknown':
                options.append(f'<option value="{genre}">{genre}</option>')
        return '\n'.join(options)
    
    def _generate_key_options(self):
        """Generate HTML options for key filter in Open Key format only."""
        # Convert standard keys to Open Key format for the filter
        standard_keys = set(track.get('key', '') for track in self.tracks if track.get('key', '') and track.get('key', '') != 'Unknown Key')
        open_keys = set()
        
        for standard_key in standard_keys:
            open_key = self.get_open_key(standard_key)
            # Only include keys that successfully converted to Open Key format
            if open_key != standard_key and self._is_open_key_format(open_key):
                open_keys.add(open_key)
            elif self._is_open_key_format(standard_key):
                # Key was already in Open Key format
                open_keys.add(standard_key)
            # Skip keys that don't convert to proper Open Key format
        
        # Sort keys in a logical order (numbers first, then d/m)
        def key_sort_key(key):
            try:
                # Extract number and suffix for proper sorting
                if key[-1] in ['d', 'm']:
                    num = int(key[:-1])
                    suffix = key[-1]
                    return (num, suffix)  # Sort by number, then d before m
                else:
                    return (999, key)  # Put invalid keys last
            except (ValueError, IndexError):
                return (999, key)  # Put invalid keys last
        
        sorted_keys = sorted(open_keys, key=key_sort_key)
        options = []
        for key in sorted_keys:
            options.append(f'<option value="{key}">{key}</option>')
        return '\n'.join(options)
    
    def _is_open_key_format(self, key):
        """Check if a key is in Open Key format (e.g., '1d', '12m')."""
        if not key or len(key) < 2:
            return False
        
        try:
            # Check if it ends with 'd' or 'm' and has a number prefix
            if key[-1] in ['d', 'm']:
                number_part = key[:-1]
                num = int(number_part)
                return 1 <= num <= 12
            return False
        except (ValueError, IndexError):
            return False
    
    def _generate_tracks_json(self):
        """Generate JSON representation of tracks for JavaScript."""
        tracks_data = []
        for track in self.tracks:
            tracks_data.append({
                'title': track.get('title', 'Unknown'),
                'artist': track.get('artist', 'Unknown'),
                'genre': track.get('genre', 'Unknown'),
                'bpm': track.get('bpm', 0),
                'key': track.get('key', ''),
                'duration': track.get('playtime', 0),
                'bitrate': track.get('bitrate', 0),
                'label': track.get('label', ''),
                'ranking': track.get('ranking', 0),
                'cues': len(track.get('cues', [])),
                'import_date': track.get('import_date', ''),
                'filesize': track.get('filesize', 0)
            })
        return json.dumps(tracks_data, ensure_ascii=False)
    
    def _track_needs_cue_alignment(self, track):
        """Check if a track needs cue alignment (50%+ cues misaligned)."""
        cues = track.get('cues', [])
        if len(cues) <= 1:  # Skip tracks with 0-1 cues
            return False
        
        bpm = track.get('bpm', 0)
        if bpm <= 0:  # Skip tracks without BPM
            return False
        
        # Find AutoGrid start time (use same filtering as alignment script)
        autogrid_start = None
        autogrid_bpm = None
        regular_cues = []
        
        for cue in cues:
            if cue.get('name') == 'AutoGrid':  # AutoGrid cue (by name, like alignment script)
                autogrid_start = float(cue.get('start', 0)) / 1000.0  # Convert ms to seconds
                autogrid_bpm = cue.get('bpm')  # Get BPM from AutoGrid
            else:  # Regular cues (not AutoGrid)
                regular_cues.append(cue.get('start', 0) / 1000.0)  # Convert ms to seconds
        
        if autogrid_start is None or len(regular_cues) == 0:
            return False
        
        # Use AutoGrid BPM if available, fallback to track BPM
        final_bpm = autogrid_bpm if autogrid_bpm else bpm
        if final_bpm <= 0:
            return False
            
        # Calculate beat duration in seconds  
        beat_duration = 60.0 / final_bpm
        
        # Check alignment for each cue
        misaligned_count = 0
        alignment_tolerance = 0.005  # 5ms tolerance
        
        for cue_time in regular_cues:
            # Calculate time relative to grid start
            relative_time = cue_time - autogrid_start
            if relative_time < 0:
                continue  # Skip cues before grid start
            
            # Find nearest beat position
            beat_number = round(relative_time / beat_duration)
            nearest_beat_time = autogrid_start + (beat_number * beat_duration)
            
            # Check if cue is misaligned
            alignment_error = abs(cue_time - nearest_beat_time)
            if alignment_error > alignment_tolerance:
                misaligned_count += 1
        
        # Return True if 50% or more cues are misaligned
        misalignment_percentage = misaligned_count / len(regular_cues)
        return misalignment_percentage >= 0.5
    
    def _get_genre_data(self):
        """Get genre data for charts."""
        genre_counts = self.stats['genre_counts'].most_common(10)
        labels = [genre for genre, count in genre_counts if genre != 'Unknown']
        data = [count for genre, count in genre_counts if genre != 'Unknown']
        return {'labels': labels, 'data': data}
    
    def _get_bpm_data(self):
        """Get BPM data for charts."""
        bpm_ranges = {
            '60-80': 0, '80-100': 0, '100-120': 0, '120-140': 0,
            '140-160': 0, '160-180': 0, '180+': 0
        }
        
        for track in self.tracks:
            bpm = track.get('bpm', 0)
            if bpm >= 60 and bpm < 80:
                    bpm_ranges['60-80'] += 1
            elif bpm >= 80 and bpm < 100:
                    bpm_ranges['80-100'] += 1
            elif bpm >= 100 and bpm < 120:
                    bpm_ranges['100-120'] += 1
            elif bpm >= 120 and bpm < 140:
                    bpm_ranges['120-140'] += 1
            elif bpm >= 140 and bpm < 160:
                    bpm_ranges['140-160'] += 1
            elif bpm >= 160 and bpm < 180:
                    bpm_ranges['160-180'] += 1
            elif bpm >= 180:
                    bpm_ranges['180+'] += 1
        
        labels = [k for k, v in bpm_ranges.items() if v > 0]
        data = [v for k, v in bpm_ranges.items() if v > 0]
        return {'labels': labels, 'data': data}
    
    def _get_key_data(self):
        """Get key data for charts."""
        key_counts = self.stats['key_counts'].most_common(12)
        labels = [key for key, count in key_counts]
        data = [count for key, count in key_counts]
        return {'labels': labels, 'data': data}
    
    def _get_quality_data(self):
        """Get quality data for charts."""
        quality_ranges = {'Lossless': 0, '320k': 0, 'Lower Quality': 0}
        
        for track in self.tracks:
            bitrate = track.get('bitrate', 0)
            if bitrate >= 1411000:  # CD quality or higher
                quality_ranges['Lossless'] += 1
            elif bitrate >= 320000:
                quality_ranges['320k'] += 1
            else:
                quality_ranges['Lower Quality'] += 1
        
        labels = [k for k, v in quality_ranges.items() if v > 0]
        data = [v for k, v in quality_ranges.items() if v > 0]
        return {'labels': labels, 'data': data}
    
    def _get_artist_data(self):
        """Get artist data for charts."""
        artist_counts = self.stats['artist_counts'].most_common(10)
        labels = [artist for artist, count in artist_counts if artist != 'Unknown']
        data = [count for artist, count in artist_counts if artist != 'Unknown']
        return {'labels': labels, 'data': data}
    
    def _get_label_data(self):
        """Get record label data for charts."""
        label_counts = self.stats['label_counts'].most_common(10)
        labels = [label for label, count in label_counts if label]
        data = [count for label, count in label_counts if label]
        return {'labels': labels, 'data': data}
    
    def _get_duration_data(self):
        """Get track duration distribution data for charts."""
        duration_ranges = {
            '0-2 min': 0, '2-4 min': 0, '4-6 min': 0, '6-8 min': 0, '8+ min': 0
        }
        
        for track in self.tracks:
            duration_minutes = track.get('playtime', 0) / 60
            if duration_minutes < 2:
                duration_ranges['0-2 min'] += 1
            elif duration_minutes < 4:
                duration_ranges['2-4 min'] += 1
            elif duration_minutes < 6:
                duration_ranges['4-6 min'] += 1
            elif duration_minutes < 8:
                duration_ranges['6-8 min'] += 1
            else:
                duration_ranges['8+ min'] += 1
        
        labels = [k for k, v in duration_ranges.items() if v > 0]
        data = [v for k, v in duration_ranges.items() if v > 0]
        return {'labels': labels, 'data': data}
    
    def _get_timeline_data(self):
        """Get import timeline data for charts."""
        import_dates = {}
        
        for track in self.tracks:
            import_date = track.get('import_date', '')
            if import_date:
                try:
                    # Parse date format like "2025/8/16" or similar
                    parts = import_date.replace('-', '/').split('/')
                    if len(parts) >= 3:
                        year = int(parts[0])
                        month = int(parts[1])
                        day = int(parts[2])
                        
                        # Create datetime object to get week number
                        date_obj = datetime(year, month, day)
                        # Get ISO week number (1-53)
                        year_week = date_obj.isocalendar()
                        iso_year = year_week[0]  # ISO year might differ from calendar year
                        week_num = year_week[1]  # Week number (1-53)
                        
                        week_key = f"{iso_year}-W{week_num:02d}"
                        import_dates[week_key] = import_dates.get(week_key, 0) + 1
                    elif len(parts) >= 2:
                        # Fallback to first day of month if only year/month provided
                        year = int(parts[0])
                        month = int(parts[1])
                        date_obj = datetime(year, month, 1)
                        year_week = date_obj.isocalendar()
                        iso_year = year_week[0]
                        week_num = year_week[1]
                        
                        week_key = f"{iso_year}-W{week_num:02d}"
                        import_dates[week_key] = import_dates.get(week_key, 0) + 1
                except (ValueError, IndexError):
                    continue
        
        if not import_dates:
            # Fallback if no import dates found
            return {'labels': ['No Date Data'], 'data': [len(self.tracks)]}
        
        # Sort by date and get labels/data
        sorted_dates = sorted(import_dates.items())
        labels = [date for date, count in sorted_dates]
        data = [count for date, count in sorted_dates]
        return {'labels': labels, 'data': data}
    
    def _analyze_key_distribution(self):
        """Analyze key distribution and identify gaps for better harmonic mixing."""
        key_counts = self.stats.get('key_counts', {})
        if not key_counts:
            return {
                'key_breakdown': [],
                'missing_keys': [],
                'underrepresented_keys': [],
                'harmonic_recommendations': [],
                'key_analysis_summary': "No key data available for analysis."
            }
        
        # Standard Camelot wheel for harmonic mixing analysis
        camelot_wheel = {
            '1A': 'Abmin', '1B': 'Bmaj', '2A': 'Ebmin', '2B': 'Gbmaj', 
            '3A': 'Bbmin', '3B': 'Dbmaj', '4A': 'Fmin', '4B': 'Abmaj',
            '5A': 'Cmin', '5B': 'Ebmaj', '6A': 'Gmin', '6B': 'Bbmaj',
            '7A': 'Dmin', '7B': 'Fmaj', '8A': 'Amin', '8B': 'Cmaj',
            '9A': 'Emin', '9B': 'Gmaj', '10A': 'Bmin', '10B': 'Dmaj',
            '11A': 'F#min', '11B': 'Amaj', '12A': 'C#min', '12B': 'Emaj'
        }
        
        # Create reverse mapping and include alternative formats
        standard_to_camelot = {}
        for camelot, standard in camelot_wheel.items():
            standard_to_camelot[standard] = camelot
            # Handle alternative formats (without maj/min suffix)
            if 'maj' in standard:
                alt_key = standard.replace('maj', '')
                standard_to_camelot[alt_key] = camelot
        
        # Analyze current key distribution
        total_keyed_tracks = sum(key_counts.values())
        avg_per_key = total_keyed_tracks / 24  # 24 keys in Camelot wheel
        
        # Create enharmonic equivalents mapping for proper counting (include both "m" and "min" suffixes)
        enharmonic_groups = {
            '1A': ['Abmin', 'G#min', 'G#m'],  # Abmin = G#min = G#m
            '1B': ['Bmaj', 'B'],       # B major
            '2A': ['Ebmin', 'D#min', 'D#m'],  # Ebmin = D#min = D#m
            '2B': ['Gbmaj', 'F#maj', 'Gb', 'F#'],  # Gbmaj = F#maj
            '3A': ['Bbmin', 'A#min', 'A#m'],  # Bbmin = A#min = A#m
            '3B': ['Dbmaj', 'C#maj', 'Db', 'C#'],  # Dbmaj = C#maj
            '4A': ['Fmin', 'Fm'],      # F minor
            '4B': ['Abmaj', 'G#maj', 'Ab', 'G#'],  # Abmaj = G#maj
            '5A': ['Cmin', 'Cm'],      # C minor
            '5B': ['Ebmaj', 'D#maj', 'Eb', 'D#'],  # Ebmaj = D#maj
            '6A': ['Gmin', 'Gm'],      # G minor
            '6B': ['Bbmaj', 'A#maj', 'Bb', 'A#'],  # Bbmaj = A#maj
            '7A': ['Dmin', 'Dm'],      # D minor
            '7B': ['Fmaj', 'F'],       # F major
            '8A': ['Amin', 'Am'],      # A minor
            '8B': ['Cmaj', 'C'],       # C major
            '9A': ['Emin', 'Em'],      # E minor
            '9B': ['Gmaj', 'G'],       # G major
            '10A': ['Bmin', 'Bm'],     # B minor
            '10B': ['Dmaj', 'D'],      # D major
            '11A': ['F#min', 'Gbmin', 'F#m', 'Gbm'], # F#min = Gbmin = F#m = Gbm
            '11B': ['Amaj', 'A'],      # A major
            '12A': ['C#min', 'Dbmin', 'C#m', 'Dbm'], # C#min = Dbmin = C#m = Dbm
            '12B': ['Emaj', 'E']       # E major
        }
        
        key_breakdown = []
        for camelot, standard in camelot_wheel.items():
            # Count all enharmonic equivalents for this key
            count = 0
            for variant in enharmonic_groups[camelot]:
                count += key_counts.get(variant, 0)
            
            percentage = (count / total_keyed_tracks * 100) if total_keyed_tracks > 0 else 0
            status = "Good" if count >= avg_per_key * 0.5 else "Low" if count > 0 else "Missing"
            
            key_breakdown.append({
                'camelot': camelot,
                'standard': standard,
                'count': count,
                'percentage': round(percentage, 1),
                'status': status
            })
        
        # Identify problematic keys
        missing_keys = [kb for kb in key_breakdown if kb['status'] == 'Missing']
        underrepresented_keys = [kb for kb in key_breakdown if kb['status'] == 'Low']
        
        # Generate harmonic mixing recommendations
        harmonic_recommendations = []
        for kb in missing_keys[:5]:  # Top 5 missing keys
            camelot = kb['camelot']
            camelot_num = int(camelot[:-1])
            is_minor = camelot.endswith('A')
            
            # Adjacent keys for harmonic mixing
            adjacent_keys = []
            for offset in [-1, 1]:  # Previous and next on wheel
                adj_num = (camelot_num + offset - 1) % 12 + 1
                adj_camelot = f"{adj_num}{'A' if is_minor else 'B'}"
                if adj_camelot in camelot_wheel:
                    adj_count = key_counts.get(camelot_wheel[adj_camelot], 0)
                    adjacent_keys.append({'key': adj_camelot, 'count': adj_count})
            
            # Relative major/minor
            relative_camelot = f"{camelot_num}{'B' if is_minor else 'A'}"
            relative_count = key_counts.get(camelot_wheel[relative_camelot], 0)
            
            harmonic_recommendations.append({
                'missing_key': kb['camelot'],
                'standard': kb['standard'],
                'adjacent_keys': adjacent_keys,
                'relative_key': {'key': relative_camelot, 'count': relative_count}
            })
        
        # Summary analysis
        missing_count = len(missing_keys)
        low_count = len(underrepresented_keys)
        
        if missing_count == 0 and low_count == 0:
            summary = "Excellent key distribution! Your library covers all major keys well."
        elif missing_count > 10:
            summary = f"Key gaps detected: {missing_count} keys missing, {low_count} underrepresented. Consider expanding your collection for better harmonic mixing options."
        else:
            summary = f"Good foundation: {missing_count} keys missing, {low_count} low. Focus on acquiring tracks in missing keys for seamless mixing."
        
        # Generate HTML for key breakdown table (default to Open Key format since that's what Traktor uses)
        # Create Open Key conversion map for default display
        openkey_map = {
            '1A': '6m', '1B': '6d', '2A': '7m', '2B': '7d', '3A': '8m', '3B': '8d',
            '4A': '9m', '4B': '9d', '5A': '10m', '5B': '10d', '6A': '11m', '6B': '11d',
            '7A': '12m', '7B': '12d', '8A': '1m', '8B': '1d', '9A': '2m', '9B': '2d',
            '10A': '3m', '10B': '3d', '11A': '4m', '11B': '4d', '12A': '5m', '12B': '5d'
        }
        
        key_breakdown_html = ""
        for key_info in sorted(key_breakdown, key=lambda x: x['count'], reverse=True):
            status_color = "#ff0000" if key_info['status'] == 'Missing' else "#ff6600" if key_info['status'] == 'Low' else "#00cc00"
            openkey_notation = openkey_map.get(key_info['camelot'], key_info['camelot'])
            key_breakdown_html += f"""
                <tr style="border-bottom: 1px solid #3d3d3d;" data-original-key="{key_info['standard']}" data-camelot="{key_info['camelot']}">
                    <td class="key-cell" style="padding: 10px; color: #ffffff;">{openkey_notation}</td>
                    <td class="standard-key-cell" style="padding: 10px; color: #ffffff;">{key_info['standard']}</td>
                    <td style="padding: 10px; text-align: right; color: #ffffff;">{key_info['count']}</td>
                    <td style="padding: 10px; text-align: right; color: #ffffff;">{key_info['percentage']}%</td>
                    <td style="padding: 10px; text-align: center;">
                        <span style="background: {status_color}; color: white; padding: 4px 8px; border-radius: 12px; font-size: 0.8em;">{key_info['status']}</span>
                    </td>
                </tr>
            """
        
        # Generate HTML for missing keys
        missing_keys_html = ""
        for missing in missing_keys:
            missing_keys_html += f"""
                <span style="background: #ff0000; color: white; padding: 6px 12px; border-radius: 15px; font-weight: bold;">
                    {missing['camelot']} ({missing['standard']})
                </span>
            """
        
        # Generate HTML for harmonic recommendations
        recommendations_html = ""
        for rec in harmonic_recommendations:
            adjacent_html = ""
            for adj in rec['adjacent_keys']:
                adjacent_html += f"""
                    <span style="background: #3d3d3d; color: #ffffff; padding: 4px 8px; border-radius: 10px; font-size: 0.85em;">
                        {adj['key']} ({adj['count']} tracks)
                    </span>
                """
            
            recommendations_html += f"""
                <div style="background: #1a1a1a; padding: 15px; border-radius: 8px; margin-bottom: 15px; border-left: 4px solid #0099ff;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                        <span style="background: #ff6600; color: white; padding: 6px 12px; border-radius: 15px; font-weight: bold;">
                            {rec['missing_key']} ({rec['standard']})
                        </span>
                        <span style="color: #cccccc; font-size: 0.9em;">Missing Key</span>
                    </div>
                    <p style="color: #ffffff; margin: 5px 0;"><strong>Mixes well with:</strong></p>
                    <div style="display: flex; flex-wrap: wrap; gap: 8px;">
                        {adjacent_html}
                        <span style="background: #00cc00; color: white; padding: 4px 8px; border-radius: 10px; font-size: 0.85em;">
                            {rec['relative_key']['key']} ({rec['relative_key']['count']} tracks)
                        </span>
                    </div>
                </div>
            """
        
        return {
            'key_breakdown_html': key_breakdown_html,
            'missing_keys_html': missing_keys_html,
            'missing_keys_display': 'block' if len(missing_keys) > 0 else 'none',
            'recommendations_html': recommendations_html,
            'recommendations_display': 'block' if len(harmonic_recommendations) > 0 else 'none',
            'key_analysis_summary': summary
        }
    
    def _generate_comprehensive_insights(self):
        """Generate comprehensive dynamic insights based on actual library data."""
        insights = []
        total_tracks = len(self.tracks)
        
        # Audio Quality Analysis
        lossless = len([t for t in self.tracks if t.get('bitrate', 0) >= 1411000])
        high_quality = len([t for t in self.tracks if 320000 <= t.get('bitrate', 0) < 1411000])
        low_quality = len([t for t in self.tracks if 0 < t.get('bitrate', 0) < 320000])
        
        if low_quality > 0:
            quality_pct = round((low_quality / total_tracks) * 100, 1)
            insights.append(f"""
                <div class="insight-item clickable-insight" onclick="showInsightTracks('low-quality')" style="cursor: pointer; padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #ff6600; border-radius: 6px; color: #ffffff;">
                    <p><strong>🎧 Audio Quality:</strong> {low_quality} tracks ({quality_pct}%) have bitrates below 320kbps. {lossless} tracks are lossless quality. Consider upgrading low quality tracks for better club sound.</p>
                    <small style="color: #cccccc;">Click to see low quality tracks</small>
                </div>
            """)
        else:
            insights.append(f"""
                <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #00cc00; border-radius: 6px; color: #ffffff;">
                    <p><strong>🎧 Audio Quality:</strong> Excellent! All tracks are 320kbps or higher. {lossless} tracks are lossless quality - perfect for professional DJ sets.</p>
                </div>
            """)
        
        # Cue Point Analysis
        well_cued = len([t for t in self.tracks if len([c for c in t.get('cues', []) if c.get('type') != 4]) >= 6])
        moderately_cued = len([t for t in self.tracks if 3 <= len([c for c in t.get('cues', []) if c.get('type') != 4]) < 6])
        poorly_cued = len([t for t in self.tracks if len([c for c in t.get('cues', []) if c.get('type') != 4]) <= 2])
        
        # Determine which cue category to highlight based on priority (worst first)
        if poorly_cued > 0:
            cue_action = 'poor-cues'
            cue_click_text = 'Click to see tracks that need more cue points'
            cue_background = '#2d2d2d'
            cue_border_color = '#ff0000'
        elif moderately_cued > 0:
            cue_action = 'moderate-cues' 
            cue_click_text = 'Click to see moderately cued tracks'
            cue_background = '#2d2d2d'
            cue_border_color = '#ff6600'
        else:
            cue_action = 'well-cued'
            cue_click_text = 'Click to see your well-cued tracks'
            cue_background = '#2d2d2d' 
            cue_border_color = '#00cc00'
        
        insights.append(f"""
            <div class="insight-item clickable-insight" onclick="showInsightTracks('{cue_action}')" style="cursor: pointer; padding: 15px; margin: 10px 0; background: {cue_background}; border-left: 4px solid {cue_border_color}; border-radius: 6px; color: #ffffff;">
                <p><strong>🎯 Cue Point Analysis:</strong> {well_cued} tracks have 6+ cue points (excellent for detailed mixing), {moderately_cued} have moderate cues (3-5), and {poorly_cued} need more cue points for better performance preparation.</p>
                <small style="color: #cccccc;">{cue_click_text}</small>
            </div>
        """)
        
        # Cue Alignment Analysis
        tracks_with_autogrid = len([t for t in self.tracks if any(cue.get('name') == 'AutoGrid' for cue in t.get('cues', []))])
        misaligned_tracks = len([t for t in self.tracks if self._track_needs_cue_alignment(t)])
        
        if tracks_with_autogrid == 0:
            insights.append(f"""
                <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #ff6600; border-radius: 6px; color: #ffffff;">
                    <p><strong>⚡ Beat Grid Alignment:</strong> Your tracks don't have AutoGrid cues configured, so cue alignment analysis isn't available. Enable AutoGrid in Traktor (Preferences → Loading → Set Beatgrid when loading track) to analyze cue alignment precision.</p>
                    <small style="color: #cccccc;">AutoGrid cues provide the beat reference needed for alignment analysis</small>
                </div>
            """)
        elif misaligned_tracks > 0:
            misaligned_pct = round((misaligned_tracks / total_tracks) * 100, 1)
            insights.append(f"""
                <div class="insight-item clickable-insight" onclick="showInsightTracks('misaligned-cues')" style="cursor: pointer; padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #ff6600; border-radius: 6px; color: #ffffff;">
                    <p><strong>⚡ Beat Grid Alignment:</strong> {misaligned_tracks} tracks ({misaligned_pct}%) have cues that are misaligned with the beat grid. Running the cue alignment tool will snap these to perfect beat positions for seamless mixing and looping.</p>
                    <small style="color: #cccccc;">Click to see tracks with misaligned cues</small>
                </div>
            """)
        else:
            insights.append(f"""
                <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #00cc00; border-radius: 6px; color: #ffffff;">
                    <p><strong>⚡ Beat Grid Alignment:</strong> Excellent! All your cues are properly aligned with the beat grid. This ensures perfect timing for seamless mixing, looping, and hot cue triggering.</p>
                </div>
            """)
        
        # Genre Distribution Analysis
        top_genres = self.stats.get('genre_counts', {}).most_common(3)
        missing_genre = len([t for t in self.tracks if t.get('genre', 'Unknown') == 'Unknown'])
        
        if top_genres:
            genre_summary = ", ".join([f"{genre} ({count})" for genre, count in top_genres])
            if missing_genre > 0:
                insights.append(f"""
                    <div class="insight-item clickable-insight" onclick="showInsightTracks('missing-genre')" style="cursor: pointer; padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #ff0000; border-radius: 6px; color: #ffffff;">
                        <p><strong>🏷️ Genre Distribution:</strong> Top genres are {genre_summary}. However, {missing_genre} tracks are missing genre tags - consider using tools like Shazam or MusicBrainz for auto-tagging.</p>
                        <small style="color: #cccccc;">Click to see tracks missing genre</small>
                    </div>
                """)
            else:
                insights.append(f"""
                    <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #00cc00; border-radius: 6px; color: #ffffff;">
                        <p><strong>🏷️ Genre Distribution:</strong> Perfect metadata! All tracks are properly tagged. Top genres: {genre_summary}. This makes for easy track selection during sets.</p>
                    </div>
                """)
        
        # BPM Analysis
        if 'avg_bpm' in self.stats and self.stats['avg_bpm'] > 0:
            avg_bpm = self.stats['avg_bpm']
            min_bpm = self.stats.get('min_bpm', 0)
            max_bpm = self.stats.get('max_bpm', 0)
            bpm_range = max_bpm - min_bpm
            
            # Energy analysis
            slow_tracks = len([t for t in self.tracks if t.get('bpm', 0) < 100])
            medium_tracks = len([t for t in self.tracks if 100 <= t.get('bpm', 0) <= 130])
            fast_tracks = len([t for t in self.tracks if t.get('bpm', 0) > 130])
            
            energy_desc = "balanced energy distribution" if slow_tracks > 0 and fast_tracks > 0 else \
                         "high-energy focused" if fast_tracks > medium_tracks else "moderate energy"
            
            insights.append(f"""
                <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #0099ff; border-radius: 6px; color: #ffffff;">
                    <p><strong>⚡ BPM Analysis:</strong> Average BPM is {avg_bpm:.1f} with range {min_bpm:.0f}-{max_bpm:.0f} ({energy_desc}). Breakdown: {slow_tracks} slow tracks (&lt;100), {medium_tracks} medium (100-130), {fast_tracks} fast (&gt;130). Great for versatile DJ sets!</p>
                </div>
            """)
        
        # Key Analysis
        key_counts = self.stats.get('key_counts', {})
        if key_counts:
            total_keyed = sum(key_counts.values())
            unknown_keys = len([t for t in self.tracks if t.get('key', 'Unknown Key') in ['Unknown Key', '']])
            key_coverage = round((total_keyed / total_tracks) * 100, 1)
            
            most_common_key = key_counts.most_common(1)[0] if key_counts else None
            
            if unknown_keys > 0:
                insights.append(f"""
                    <div class="insight-item clickable-insight" onclick="showInsightTracks('missing-keys')" style="cursor: pointer; padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #ff6600; border-radius: 6px; color: #ffffff;">
                        <p><strong>🎹 Key Analysis:</strong> {key_coverage}% of tracks have key information. {unknown_keys} tracks need key detection for harmonic mixing. Most common key: {most_common_key[0] if most_common_key else 'N/A'}.</p>
                        <small style="color: #cccccc;">Click to see tracks missing key information</small>
                    </div>
                """)
            else:
                insights.append(f"""
                    <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #00cc00; border-radius: 6px; color: #ffffff;">
                        <p><strong>🎹 Key Analysis:</strong> Excellent! All tracks have key information for harmonic mixing. Most common key: {most_common_key[0] if most_common_key else 'N/A'}. Perfect for seamless, professional transitions.</p>
                    </div>
                """)
        
        # Library Organization Insights
        avg_duration = self.stats.get('total_duration', 0) / total_tracks if total_tracks > 0 else 0
        duration_str = f"{int(avg_duration // 60)}:{int(avg_duration % 60):02d}"
        
        insights.append(f"""
            <div class="insight-item" style="padding: 15px; margin: 10px 0; background: #2d2d2d; border-left: 4px solid #0099ff; border-radius: 6px; color: #ffffff;">
                <p><strong>📚 Library Stats:</strong> {total_tracks} tracks averaging {duration_str} each. Total library: {self.format_duration(self.stats.get('total_duration', 0))} of music. File size: {self.format_filesize(self.stats.get('total_filesize', 0))}. Perfect size for diverse DJ sets!</p>
            </div>
        """)
        
        return '\n'.join(insights) if insights else "<p style='text-align: center; padding: 40px; color: #cccccc;'>✨ Your library looks well-organized! Keep up the great work with metadata and quality control.</p>"
    
    def _generate_javascript_functions(self):
        """Generate JavaScript functions for interactivity."""
        # Import the JavaScript functions from separate file for cleaner code
        try:
            from js_functions import JAVASCRIPT_FUNCTIONS
            return JAVASCRIPT_FUNCTIONS
        except ImportError:
            # Fallback minimal JavaScript if js_functions.py doesn't exist
            pass
        
        return """
            // Minimal JavaScript functions
            function showTab(tabName) {
                document.querySelectorAll('.tab-content').forEach(tab => {
                    tab.classList.remove('active');
                });
                document.querySelectorAll('.nav-tab').forEach(tab => {
                    tab.classList.remove('active');
                });
                
                document.getElementById(tabName).classList.add('active');
                event.target.classList.add('active');
                
                if (tabName === 'analytics') {
                    initializeAnalyticsCharts();
                }
        }
        
        function applyFilters() {
                // Basic filter functionality
                console.log('Filters applied');
            }
            
        function initializeAnalyticsCharts() {
                // Basic chart initialization
            console.log('Analytics charts initialized');
        }
            """


def main():
    if len(sys.argv) != 2:
        print("Usage: python traktor_library_analyzer.py <traktor_collection.nml>")
        sys.exit(1)
    
    nml_file = sys.argv[1]
    output_file = 'traktor_library_report.html'
    
    print("🎵 Traktor Library Analyzer")
    print("=" * 40)
    
    # Initialize analyzer
    analyzer = TraktorLibraryAnalyzer(nml_file)
    
    print(f"📁 Parsing NML file: {nml_file}")
    analyzer.parse_nml()
    
    print("📊 Calculating statistics...")
    analyzer.calculate_statistics()
    
    print(f"📄 Generating HTML report: {output_file}")
    analyzer.generate_html_report(output_file)
    
    print("\n✅ Analysis complete!")
    print(f"📊 Total tracks analyzed: {analyzer.stats['total_tracks']:,}")
    print(f"⏱️  Total duration: {analyzer.format_duration(analyzer.stats['total_duration'])}")
    print(f"💾 Total size: {analyzer.format_filesize(analyzer.stats['total_filesize'])}")
    print(f"🎯 Total cue points: {analyzer.stats['total_cues']:,} across {analyzer.stats['tracks_with_cues']:,} tracks")
    
    # Show insight metrics for debugging
    total_tracks = len(analyzer.tracks)
    missing_genre = len([t for t in analyzer.tracks if t.get('genre', 'Unknown') == 'Unknown'])
    low_quality = len([t for t in analyzer.tracks if t.get('bitrate', 0) < 320000 and t.get('bitrate', 0) > 0])
    well_cued = len([t for t in analyzer.tracks if len([c for c in t.get('cues', []) if c.get('type') != 4]) >= 6])
    poorly_cued = len([t for t in analyzer.tracks if len([c for c in t.get('cues', []) if c.get('type') != 4]) <= 2])
    missing_keys = len([t for t in analyzer.tracks if t.get('key', 'Unknown Key') in ['Unknown Key', '']])
    misaligned_cues = len([t for t in analyzer.tracks if analyzer._track_needs_cue_alignment(t)])
    
    print(f"📊 Insight metrics:")
    print(f"   • Missing genre: {missing_genre}/{total_tracks} tracks")
    print(f"   • Low quality: {low_quality}/{total_tracks} tracks")
    print(f"   • Well-cued (6+ cues): {well_cued}/{total_tracks} tracks")
    print(f"   • Poorly cued (≤2 cues): {poorly_cued}/{total_tracks} tracks")
    print(f"   • Missing keys: {missing_keys}/{total_tracks} tracks")
    print(f"   • Misaligned cues: {misaligned_cues}/{total_tracks} tracks")
    
    print(f"\n🌐 Open {output_file} in your web browser to view the full report!")

if __name__ == "__main__":
    main()
