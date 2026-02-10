import os
import re
import csv
import pdfplumber
from flask import Flask, render_template, request, send_from_directory
from werkzeug.utils import secure_filename
from typing import List, Dict

# Predefined criteria
required_skills = {'Python', 'SQL', 'Git'}
min_experience_years = 1
ALLOWED_EXTENSIONS = {'pdf', 'txt'}
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'data/'

# Function to check if file has allowed extension
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Function to extract data from resume text
def parse_resume(resume_text: str):
    data = {
        "Name": extract_name(resume_text),
        "Email": extract_email(resume_text),
        "Phone": extract_phone(resume_text),
        "Skills": extract_skills(resume_text),
        "Experience": extract_experience(resume_text),
        "Education": extract_education(resume_text),
    }
    return data

# Updated function to extract the name from the resume
def extract_name(text: str) -> str:
    lines = text.splitlines()
    for line in lines:
        # Ensure the line is not empty and does not start with specific keywords like "Email" or "Phone"
        if line.strip() and not any(keyword in line.lower() for keyword in ['email', 'phone']):
            return line.strip()
    return "Unknown"  # If no valid name found

def extract_email(text):
    match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)
    return match.group(0) if match else "N/A"

def extract_phone(text):
    match = re.search(r'\+?\d{1,4}?[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{3}[-.\s]?\d{4}', text)
    return match.group(0) if match else "N/A"

def extract_skills(text):
    skills = [skill for skill in required_skills if skill.lower() in text.lower()]
    return skills

def extract_experience(text):
    match = re.search(r'\d+\s*year[s]?', text)
    return int(match.group(0).split()[0]) if match else 0

def extract_education(text):
    if "Bachelor" in text:
        return "Bachelor's"
    elif "Master" in text:
        return "Master's"
    elif "PhD" in text:
        return "PhD"
    return "Unknown"

# Function to determine shortlisting status based on criteria
def shortlisting_logic(candidate_data):
    reason = ""
    if not set(required_skills).issubset(candidate_data["Skills"]):
        reason = "Missing required skills"
    elif int(candidate_data["Experience"]) < min_experience_years:
        reason = "Not enough experience"
    return {
        "Shortlisted": "Yes" if reason == "" else "No",
        "Reason": reason
    }

# Route to display the homepage
@app.route('/')
def home():
    return render_template('index.html')

# Route to handle multiple file uploads and parsing resumes
@app.route('/upload', methods=['POST'])
def upload_resumes():
    if 'file' not in request.files:
        return "No file part"
    
    files = request.files.getlist('file')
    
    if not files:
        return "No files selected"
    
    parsed_data_list = []
    
    for file in files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            # Parse the uploaded resume
            with open(filepath, 'rb') as f:
                resume_text = extract_text_from_file(f, filename)
            
            parsed_data = parse_resume(resume_text)
            shortlisted_data = shortlisting_logic(parsed_data)
            parsed_data.update(shortlisted_data)
            parsed_data_list.append(parsed_data)

    # Save all parsed data to CSV
    save_to_csv(parsed_data_list)

    # Render the result page with parsed and shortlisting data
    return render_template('index.html', resume_data=parsed_data_list[0], file_ready=True)

# Function to extract text from both PDF and TXT files
def extract_text_from_file(file, filename):
    if filename.lower().endswith('.pdf'):
        return extract_text_from_pdf(file)
    elif filename.lower().endswith('.txt'):
        return extract_text_from_txt(file)
    return ""

# Extract text from PDF file using pdfplumber
def extract_text_from_pdf(file):
    with pdfplumber.open(file) as pdf:
        text = ""
        for page in pdf.pages:
            text += page.extract_text()
    return text

# Extract text from TXT file
def extract_text_from_txt(file):
    return file.read().decode("utf-8")

# Function to save the parsed data to CSV
def save_to_csv(data: List[Dict[str, str]]):
    output_file = 'output/shortlisted_candidates.csv'
    
    # Ensure the output folder exists, if not create it
    if not os.path.exists('output'):
        os.makedirs('output')

    keys = data[0].keys()
    with open(output_file, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        if os.path.getsize(output_file) == 0:  # Write header only if the file is empty
            writer.writeheader()
        writer.writerows(data)

# Route to allow downloading the CSV file
@app.route('/download')
def download_file():
    return send_from_directory('output', 'shortlisted_candidates.csv', as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True,port=5001)
