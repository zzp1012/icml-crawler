import os
import json
import requests
import PyPDF2
import re
import io
from typing import List, Dict, Any, Tuple, Optional
import time
import random


def clean_email(email: str) -> str:
    """
    Clean email address by removing unwanted hyphens and formatting issues.
    
    Args:
        email: Raw email address that might contain hyphens from line breaks
        
    Returns:
        Cleaned email address
    """
    # Remove hyphens that appear before @ symbol (line break artifacts)
    email = re.sub(r'-+@', '@', email)
    
    # Remove hyphens that appear in the local part (before @) if they seem to be line break artifacts
    # This is more conservative - only remove if there are multiple hyphens or if it looks like a line break
    if '@' in email:
        local_part, domain_part = email.split('@', 1)
        # Remove hyphens at the end of local part (common line break pattern)
        local_part = re.sub(r'-+$', '', local_part)
        # Remove hyphens at the beginning of local part
        local_part = re.sub(r'^-+', '', local_part)
        # Remove isolated hyphens (hyphens surrounded by letters that look like line breaks)
        local_part = re.sub(r'([a-zA-Z])-([a-zA-Z])', r'\1\2', local_part)
        email = local_part + '@' + domain_part
    
    # Remove any remaining whitespace
    email = email.strip()
    
    return email

def extract_correspondence_from_pdf(pdf_url: str, max_retries: int = 5) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract correspondence author name and email from PDF.
    
    Args:
        pdf_url: URL to the PDF file
        
    Returns:
        Tuple of (author_name, email) or (None, None) if not found
    """
    for attempt in range(max_retries):
        try:
            print(f"Attempt {attempt+1} of {max_retries} to extract correspondence from {pdf_url}")

            # Download PDF
            response = requests.get(pdf_url, timeout=30)
            response.raise_for_status()
            
            # Read PDF content
            pdf_file = io.BytesIO(response.content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
        
            if len(pdf_reader.pages) == 0:
                return None, None
            
            # Extract text from first page
            first_page = pdf_reader.pages[0]
            text = first_page.extract_text()
            break
        
        except Exception as e:
            print(f"Error extracting correspondence from PDF {pdf_url}: {e}")
            if attempt < max_retries - 1:
                wait_time = (2 ** attempt) + random.uniform(0, 1)
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"Max retries reached. Giving up.")
                return None, None    
    
    try:
        # Clean up text to handle line breaks in emails
        # Remove hyphens followed by newlines (common in PDF text extraction)
        text = re.sub(r'-\s*\n\s*', '', text)
        # Also handle cases where emails might be split across lines without hyphens
        text = re.sub(r'([a-zA-Z0-9._%+-]+)\s*\n\s*(@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', r'\1\2', text)
        
        # Look for correspondence patterns
        # Common patterns for correspondence information
        patterns = [
            r'Correspondence[^:]*:\s*([^<\n]+)\s*<([^>]+)>',  # "Correspondence: Name <email>"
            r'Correspondence[^:]*:\s*([^,\n]+)[,\s]*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',  # "Correspondence: Name, email"
            r'Corresponding author[^:]*:\s*([^<\n]+)\s*<([^>]+)>',  # "Corresponding author: Name <email>"
            r'Corresponding author[^:]*:\s*([^,\n]+)[,\s]*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',  # "Corresponding author: Name, email"
            r'Contact[^:]*:\s*([^<\n]+)\s*<([^>]+)>',  # "Contact: Name <email>"
            r'Contact[^:]*:\s*([^,\n]+)[,\s]*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',  # "Contact: Name, email"
            r'([^<\n]+)\s*<([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})>',  # "Name <email>" (general pattern)
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            if matches:
                # Take the first match
                name, email = matches[0]
                name = name.strip().rstrip(',').strip()
                email = email.strip()
                
                # Clean up email by removing unwanted hyphens and line breaks
                email = clean_email(email)
                
                # Basic validation
                if '@' in email and '.' in email and len(name) > 1:
                    return name, email
        
        # If no correspondence pattern found, look for any email in the text
        # and try to associate it with a nearby name
        email_pattern = r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})'
        emails = re.findall(email_pattern, text)
        
        if emails:
            # Try to find the first email and associate it with nearby text
            first_email = emails[0]
            first_email = clean_email(first_email)
            
            # Look for text before the email that might be a name
            name_pattern = r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s*[<,\s]*' + re.escape(first_email)
            name_match = re.search(name_pattern, text)
            
            if name_match:
                return name_match.group(1).strip(), first_email
            else:
                return None, first_email
        
        return None, None
        
    except Exception as e:
        print(f"Error extracting correspondence from PDF {pdf_url}: {e}")
        return None, None

def extract_paper_info(json_url: str, extract_correspondence: bool = True, num_papers: int = -1) -> List[Dict[str, Any]]:
    """
    Extract title, first author name, PDF page, and correspondence info from ICML 2025 papers JSON.
    
    Args:
        json_url: URL to the ICML 2025 JSON file
        extract_correspondence: Whether to extract correspondence info from PDFs
        
    Returns:
        List of dictionaries containing paper information
    """
    try:
        # Fetch the JSON data
        response = requests.get(json_url)
        response.raise_for_status()
        
        # Parse JSON data
        papers_data = response.json()
        
        extracted_info = []
        
        for i, paper in enumerate(papers_data):
            if num_papers != -1 and i >= num_papers:
                break
            print(f"Processing paper {i+1}/{len(papers_data)}: {paper.get('title', 'N/A')[:50]}...")
            
            # Extract title
            title = paper.get('title', 'N/A')
            
            # Extract first author name
            # The 'author' field contains semicolon-separated author names
            authors = paper.get('author', '')
            first_author = authors.split(';')[0] if authors else 'N/A'
            
            # Extract PDF page/link
            pdf_url = paper.get('pdf', 'N/A')
            
            # Initialize correspondence info
            correspondence_author = None
            correspondence_email = None
            
            # Extract correspondence information from PDF if requested and PDF URL exists
            if extract_correspondence and pdf_url != 'N/A':
                try:
                    correspondence_author, correspondence_email = extract_correspondence_from_pdf(pdf_url)
                except Exception as e:
                    print(f"  Error extracting correspondence: {e}")
            
            paper_info = {
                'title': title,
                'first_author': first_author,
                'pdf_url': pdf_url,
                'correspondence_author': correspondence_author,
                'correspondence_email': correspondence_email,
            }
            
            extracted_info.append(paper_info)
        
        return extracted_info
        
    except requests.RequestException as e:
        print(f"Error fetching data: {e}")
        return []
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON: {e}")
        return []
    except Exception as e:
        print(f"Unexpected error: {e}")
        return []

def save_to_csv(paper_info: List[Dict[str, Any]], filename: str):
    """
    Save extracted paper information to a CSV file.
    
    Args:
        paper_info: List of paper information dictionaries
        filename: Output CSV filename
    """
    import csv
    
    if not paper_info:
        print("No data to save.")
        return
    
    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['title', 'first_author', 'pdf_url', 'correspondence_author', 'correspondence_email']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        for paper in paper_info:
            writer.writerow(paper)
    
    print(f"Data saved to {filename}")

def print_sample_papers(paper_info: List[Dict[str, Any]], num_samples: int = 5):
    """
    Print a sample of papers for verification.
    
    Args:
        paper_info: List of paper information dictionaries
        num_samples: Number of sample papers to print
    """
    if not paper_info:
        print("No papers found.")
        return
    
    print(f"\nSample of {min(num_samples, len(paper_info))} papers:")
    print("-" * 80)
    
    for i, paper in enumerate(paper_info[:num_samples]):
        print(f"\n{i+1}. Title: {paper['title']}")
        print(f"   First Author: {paper['first_author']}")
        print(f"   PDF URL: {paper['pdf_url']}")
        print(f"   Correspondence: {paper['correspondence_author']} ({paper['correspondence_email']})")

if __name__ == "__main__":
    # URL to the ICML 2025 JSON file
    json_url = "https://raw.githubusercontent.com/papercopilot/paperlists/refs/heads/main/icml/icml2020.json"
    conference = os.path.basename(json_url).split('.')[0]
    
    print(f"Extracting paper information from {conference}...")
    print("Note: This will download and process PDF files, which may take some time.")
    
    # For testing, you can limit the number of papers processed
    # Set TEST_MODE = True and adjust NUM_PAPERS_TO_PROCESS for testing
    TEST_MODE = False
    
    if TEST_MODE:
        NUM_PAPERS_TO_PROCESS = 10
        print(f"TEST MODE: Processing only first {NUM_PAPERS_TO_PROCESS} papers")
    else:
        NUM_PAPERS_TO_PROCESS = -1
        print("Processing all papers")
    
    # Extract paper information
    papers = extract_paper_info(json_url, extract_correspondence=True, num_papers=NUM_PAPERS_TO_PROCESS)
    
    if papers:
        print(f"Successfully extracted information for {len(papers)} papers.")
        
        # Print sample papers
        print_sample_papers(papers)
        
        # Save to CSV
        save_to_csv(papers, filename=f'{conference}_papers.csv')
        
        # Print summary statistics
        print(f"\nSummary:")
        print(f"Total papers: {len(papers)}")
        print(f"Papers with PDF URLs: {sum(1 for p in papers if p['pdf_url'] != 'N/A')}")
        print(f"Papers with first author: {sum(1 for p in papers if p['first_author'] != 'N/A')}")
        print(f"Papers with correspondence author: {sum(1 for p in papers if p['correspondence_author'] is not None)}")
        print(f"Papers with correspondence email: {sum(1 for p in papers if p['correspondence_email'] is not None)}")
        
        # Option to process only a subset for testing
        print(f"\nTo process only the first N papers for testing, modify the code:")
        print(f"papers = extract_paper_info(json_url, extract_correspondence=True)[:N]")
        
    else:
        print("Failed to extract paper information.")