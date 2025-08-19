#!/usr/bin/env python3
"""
Traktor NML Cue Alignment Script

This script aligns all cues in a Traktor NML file to the AutoGrid.
It calculates the nearest beat position for each cue based on the track's BPM
and updates the cue positions accordingly.

Usage:
    python align_cues_to_autogrid.py collection.nml [output.nml]
"""

import xml.etree.ElementTree as ET
import sys
import os
import argparse
from typing import List, Tuple, Optional


def parse_time_to_seconds(time_str: str) -> float:
    """Convert Traktor time format to seconds."""
    try:
        # Traktor stores time in milliseconds, so divide by 1000
        return float(time_str) / 1000.0
    except ValueError:
        return 0.0


def seconds_to_traktor_time(seconds: float) -> str:
    """Convert seconds back to Traktor time format."""
    return f"{seconds * 1000.0:.6f}"


def find_nearest_beat_position(cue_time: float, bpm: float, grid_start: float) -> float:
    """
    Find the nearest beat position for a given cue time.
    
    Args:
        cue_time: Cue time in seconds
        bpm: Beats per minute
        grid_start: AutoGrid start time in seconds
    
    Returns:
        Nearest beat position in seconds
    """
    if bpm <= 0:
        return cue_time
    
    # Calculate beat duration in seconds
    beat_duration = 60.0 / bpm
    
    # Calculate how many beats from grid start to cue time
    time_from_grid = cue_time - grid_start
    
    if time_from_grid < 0:
        # If cue is before grid start, return original position
        return cue_time
    
    # Calculate the nearest beat number
    beat_number = round(time_from_grid / beat_duration)
    
    # Calculate the aligned position
    aligned_time = grid_start + (beat_number * beat_duration)
    
    return aligned_time


def process_track_cues(track_element: ET.Element) -> int:
    """
    Process cues for a single track and align them to AutoGrid.
    
    Args:
        track_element: XML element representing a track
    
    Returns:
        Number of cues aligned
    """
    # Find AutoGrid cue and extract BPM and start time
    autogrid_cue = None
    bpm = None
    grid_start = None
    
    for cue in track_element.findall('.//CUE_V2'):
        if cue.get('NAME') == 'AutoGrid':
            autogrid_cue = cue
            # AutoGrid START is in milliseconds like other time values
            grid_start = parse_time_to_seconds(cue.get('START', '0'))
            
            # Find BPM in GRID element
            grid_element = cue.find('.//GRID')
            if grid_element is not None:
                bpm = float(grid_element.get('BPM', '0'))
            break
    
    if not autogrid_cue or bpm is None or grid_start is None:
        print(f"  Warning: No AutoGrid found for track")
        return 0
    
    print(f"  AutoGrid: BPM={bpm}, Start={grid_start:.3f}s")
    
    # Process all other cues (not AutoGrid)
    aligned_count = 0
    for cue in track_element.findall('.//CUE_V2'):
        if cue.get('NAME') != 'AutoGrid':
            original_time = parse_time_to_seconds(cue.get('START', '0'))
            
            # Align to nearest beat
            aligned_time = find_nearest_beat_position(original_time, bpm, grid_start)
            
            # Update cue position if it changed
            if abs(aligned_time - original_time) > 0.005:  # Only update if difference > 5ms
                cue.set('START', seconds_to_traktor_time(aligned_time))
                print(f"    Cue {cue.get('HOTCUE', '?')}: {original_time:.3f}s -> {aligned_time:.3f}s")
                aligned_count += 1
    
    return aligned_count


def align_cues_to_autogrid(input_file: str, output_file: Optional[str] = None) -> None:
    """
    Main function to align cues in NML file to AutoGrid.
    
    Args:
        input_file: Path to input NML file
        output_file: Path to output NML file (optional)
    """
    if not os.path.exists(input_file):
        print(f"Error: Input file '{input_file}' not found.")
        return
    
    # Parse XML file
    try:
        tree = ET.parse(input_file)
        root = tree.getroot()
    except ET.ParseError as e:
        print(f"Error parsing XML file: {e}")
        return
    
    # Find all track entries (only those with actual track data)
    entries = root.findall('.//ENTRY')
    if not entries:
        print("No track entries found in NML file.")
        return
    
    # Filter to only actual tracks (those with TITLE attribute)
    track_entries = [entry for entry in entries if entry.get('TITLE') is not None]
    
    if not track_entries:
        print("No actual tracks found in NML file.")
        return
        
    print(f"Found {len(track_entries)} tracks in {input_file}")
    
    # Process each track
    total_aligned = 0
    for i, entry in enumerate(track_entries, 1):
        # Get track info for display
        title = entry.get('TITLE', 'Unknown')
        artist = entry.get('ARTIST', 'Unknown')
        track_name = f"{artist} - {title}"
        
        print(f"\n[{i}/{len(track_entries)}] Processing: {track_name}")
        
        # Process cues for this track
        aligned_count = process_track_cues(entry)
        total_aligned += aligned_count
        
        if aligned_count == 0:
            print("  No cues aligned")
    
    # Determine output file
    if output_file is None:
        base_name = os.path.splitext(input_file)[0]
        output_file = f"{base_name}_aligned.nml"
    
    # Write modified file
    try:
        tree.write(output_file, encoding='UTF-8', xml_declaration=True)
        print(f"\nSuccessfully aligned {total_aligned} cues across {len(track_entries)} tracks")
        print(f"Output saved to: {output_file}")
    except Exception as e:
        print(f"Error writing output file: {e}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Align cues in Traktor NML file to AutoGrid",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python align_cues_to_autogrid.py collection.nml
  python align_cues_to_autogrid.py collection.nml aligned_collection.nml
        """
    )
    
    parser.add_argument('input_file', help='Input NML file path')
    parser.add_argument('output_file', nargs='?', help='Output NML file path (optional)')
    
    args = parser.parse_args()
    
    align_cues_to_autogrid(args.input_file, args.output_file)


if __name__ == '__main__':
    main()
