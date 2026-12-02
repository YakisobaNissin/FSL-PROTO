# FSL Paper and Video Assignments

## Paper

### Member 1 — Introduction, Background, and Related Work

Humanize the wording, improve paragraph flow, shorten wordy sentences, and remove repeated explanations.

### Member 2 — Abstract, Conclusion and Recommendations

Make the abstract concise and natural. Refine the conclusion so it clearly summarizes the findings and gives recommendations supported by the results.

### Member 3 — Experiments, Results, and Reference Checking

Humanize the procedures and discussion of findings. Check that citations support their claims, reference details are correct, and numbering and IEEE formatting are consistent.

### Instructions for everyone

- Use Track Changes or suggestions.
- Preserve technical meaning, numbers, equations, citations, and necessary limitations.
- Remove unnecessary commentary and repetition while maintaining an academic tone.
- Leave figures, captions, and tables unchanged.

## Video

Target duration: 12–15 minutes. Aim for about 13 minutes and keep the final edit within the required range.

### Contents outline

1. Project introduction, problem background, and objectives
2. Dataset presentation
3. Preprocessing and feature extraction
4. SVM methodology and training explanation
5. Application code overview
6. Actual working-app demonstration
7. Results and interpretation
8. Conclusion, limitations, and recommendations

### Member 1 — Datasets, Preprocessing, and Model Training

Approximately 4½–5 minutes.

- Introduce both datasets, their sources, sample data, classes, and partitions.
- Explain MediaPipe landmark extraction and normalization.
- Explain the difference between the 63-feature fingerspelling input and 2,128-feature conversational input.
- Explain why RBF SVM was used and briefly show the relevant training code.
- Explain the shared notebook workflow once, then highlight differences between the models.

### Member 2 — Application Code and System Demonstration

Approximately 3½–4 minutes.

- Briefly explain the application flow: camera → landmarks → features → saved SVM → prediction → text.
- Show the code responsible for camera input, feature extraction, prediction, and text output. Explain its purpose without reading every line.
- Focus on how the app uses the trained models; Member 1 covers model training.
- Launch the main app and identify its main controls.
- Demonstrate fingerspelling entering text.
- Record a conversational sign, review its prediction, and confirm it into the same text area.
- Briefly demonstrate editing or copying the output.

### Member 3 — Introduction, Results, and Conclusion

Approximately 4–4½ minutes, split between the opening and closing portions.

- Introduce the project title, members, problem, objectives, and intended users.
- Present the results table and confusion matrices from the actual experiments.
- Explain fingerspelling test accuracy of 98.11% (1,712/1,745 usable test images).
- Explain conversational test accuracy of 97.59% (81/83 test clips).
- Distinguish the conversational cross-validation score of 92.17% from its held-out test accuracy.
- Explain one classification error and the distinction between dataset accuracy and webcam prediction scores.
- Summarize the contribution, limitations, and recommendations.

### Presentation order

Member 3 introduction → Member 1 → Member 2 → Member 3 results and conclusion.

### Recording instructions

- Everyone records their own assigned segment.
- Include actual screen recordings of the working application producing predictions.
- Acknowledge dataset sources and use actual generated results.
- Keep explanations concise; do not read both notebooks line by line.
- The instructions require algorithm execution using the actual dataset but do not explicitly demand retraining in the video. Showing saved-model predictions on actual dataset samples can make that coverage clearer; confirm with the instructor if training execution is specifically expected.
- Editing is allowed, but preserve the actual system behavior and do not misrepresent processing time.
- Use the main app for the shared text-entry demonstration. The separate evidence-capture tool illustrates landmarks and prediction output.
- Export one MP4, at least 720p; 1080p is recommended.
