# JuCut
AIGC platform for generating advertising videos based on viral short dramas
Core Process: 
Audio Extraction: Extract high-quality audio from the input raw short video clips.

Automatic Speech Recognition (ASR): Recognize the extracted audio and generate timestamped text.

Subtitle Generation: Convert the speech recognition results into subtitle files with specific timecode formats (e.g., SRT/VTT).

Plot Analysis & Script Generation: Semantic Segmentation: Divide the plot into different logical segments based on context.

Sentiment Analysis: Identify the emotional fluctuations (e.g., climax, suspense, plot twist) in each segment.

Keyword Extraction: Extract core selling points and conflict points.

Script Generation: Generate a specific format editing script (including time ranges and editing instructions) based on the logic of viral ads (e.g., the golden first 3 seconds, plot twists, hooks). Auto Video Editing: Based on the generated editing script, the video editing module is driven to accurately cut and splice the original video, and can selectively add subtitles, transitions and special effects to generate the final advertising video.
