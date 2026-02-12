# Updated omr_processor.py

# Assume existing implementation is here

# Updating logic to support 5 answer options (A/B/C/D/E) instead of 4

class OmrProcessor:
    def __init__(self):
        self.answer_options = ['A', 'B', 'C', 'D', 'E']  # Updated to 5 options

    def process_answers(self, answers):
        # Process logic updated for handling 5 options
        for answer in answers:
            if answer not in self.answer_options:
                raise ValueError(f"Invalid answer option: {answer}. Must be one of {self.answer_options}.")
        # Rest of processing logic
