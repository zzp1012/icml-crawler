import os
import openai
import pandas as pd
from typing import List, Dict, Optional
import time
import logging
from datetime import datetime
import requests
import json
import random

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ICMLEmailGenerator:
    def __init__(self, api_key: str, base_url: str = Optional[None]):
        """Initialize the email generator with OpenAI API key and optional base URL"""
        if base_url:
            self.client = openai.OpenAI(api_key=api_key, base_url=base_url)
        else:
            self.client = openai.OpenAI(api_key=api_key)
        self.candidate_bio = """
        Junchi Yan is a Professor and Assistant Director with School of Artificial Intelligence, 
        Shanghai Jiao Tong University, Shanghai, China. Before that, he was a full-time Senior 
        Research Staff Member with IBM Research (7 years) and later an affiliated consultant 
        Senior Researcher with AWS AI Lab (3 years). His research interests include machine 
        learning and AI4Science especially for math and quantum. He has published over 200 top 
        conference papers especially in machine learning, with citation over 28000. He is the 
        Associate Editor for IEEE TPAMI, Pattern Recognition etc. He is a Fellow of IAPR. He 
        received the IEEE CS AI'10 to Watch Award 2024, and CVPR 2024 Best Paper Candidate. 
        His graduated PhD students now are AP with Fudan and SJTU etc.
        """
    
    def read_csv_file(self, csv_file_path: str) -> List[Dict[str, str]]:
        """
        Read CSV file and extract name, email addresses, and paper titles
        Expected CSV format: columns named 'name', 'email', and 'title'
        """
        try:
            df = pd.read_csv(csv_file_path)
            
            # Clean column names (remove whitespace)
            df.columns = df.columns.str.strip()
            
            # Check if required columns exist
            required_columns = ['correspondence_author','correspondence_email', 'title']
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                logger.error(f"Missing required columns: {missing_columns}")
                logger.info(f"Available columns: {list(df.columns)}")
                return []
            
            # Convert to list of dictionaries
            contacts = []
            for _, row in df.iterrows():
                if pd.notna(row['correspondence_author']) and pd.notna(row['correspondence_email']) and pd.notna(row['title']):
                    contacts.append({
                        'name': str(row['correspondence_author']).strip(),
                        'email': str(row['correspondence_email']).strip(),
                        'title': str(row['title']).strip()
                    })
            
            logger.info(f"Successfully loaded {len(contacts)} contacts from CSV")
            return contacts
            
        except Exception as e:
            logger.error(f"Error reading CSV file: {str(e)}")
            return []
    
    def generate_personalized_email(self, recipient_name: str, paper_title: str) -> Optional[str]:
        """
        Generate a personalized email using OpenAI API
        """
        # Get recipient summary using the search function
        summary = ""
        try:
            summary = self.search_author_by_name_and_paper(recipient_name, paper_title)
        except Exception as e:
            logger.warning(f"Failed to get summary for {recipient_name}: {str(e)}")
            summary = "Unable to retrieve detailed background information."
        
        
        prompt = f"""
        You are Prof. Junchi Yan writing a personal email to {recipient_name} asking for their vote in the ongoing ICML Board Election.

        RECIPIENT BACKGROUND INFORMATION:
        {summary}

        Based on the recipient's background information above, write a concise, personalized email (150-200 words) that:
        1. Addresses {recipient_name} personally with brief reference to their work (maximum 2 lines). 
        2. Mentions your candidacy for ICML Board Election, Kindly asks for their support if they receive the voting email from ICML.
        4. Kindly reminds them to check spam folder for voting email, and if they voted, please kindly remind that they can update their voting using the same link in the voting email.

        My background to reference:
        {self.candidate_bio}

        Key research connections to highlight if relevant:
        - AI4Science (math, quantum computing)
        - foundations of machine learning (optimization, theory, etc.)
        - Graph neural networks and optimization
        - Industry experience (IBM Research, AWS AI Lab)
        - Machine learning theory and applications

        Requirements:
        - Write in first person as Junchi Yan, and use plain language as much as possible.
        - Use "It is noted that " to begin with.
        - Keep it concise (150-200 words max)
        - Show familiarity with their work based on the summary provided
        - Be polite and professional, but avoid excessive praise or flattery
        - Avoid words like "admiring," "fascinating," "brilliant," "outstanding," etc.
        - Also, avoid words like "ensure". Be Polite as much as possible.
        - Use neutral, respectful language like "I've noted your work on..." or "Your research in..."
        - First paragraph addressing their work should be no more than 2 lines
        - Include clear subject line
        - If the summary is limited, focus on general research interests but maintain a personal tone
        - Add one sentence after addressing the recipient personally: something like "Hence, I guess you are probably the one who is qualified to vote."
        - Add the personal website of Junchi Yan https://thinklab.sjtu.edu.cn/ at the end of the email after the name and affiliation of Junchi Yan.
        - An election poster is attached to the email. Please add it to the email.
        - Be sure mention several reason for candidacy in bullets:
            1. few AI4Science, AI+quantum guys in current board;
            2. few voice from Asia, diversity;
            3. high citation and active publication in ICML;
            4. actively serving as Associate Editor for IEEE TPAMI, and (Senior) Area Chair for ICML, ICLR, NeurIPS, etc, Fellow of IAPR.
        - Subject line: Expect for Your Support in the ICML Board Election
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",  # Using cost-effective model
                messages=[
                    {"role": "system", "content": "You are Prof. Junchi Yan writing personalized emails to colleagues for the ICML Board Election. Use the provided recipient background information to create meaningful connections between your work and theirs. Write concisely and authentically."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=400,
                temperature=0.6
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error generating email: {str(e)}")
            return None
    
    def process_contacts(self, csv_file_path: str, output_file: str, delay: float = 1.0):
        """
        Process all contacts and generate personalized emails
        """
        contacts = self.read_csv_file(csv_file_path)
        
        if not contacts:
            logger.error("No contacts found or error reading CSV file")
            return
        
        generated_emails = []
        
        for i, contact in enumerate(contacts, 1):
            logger.info(f"Processing contact {i}/{len(contacts)}: {contact['name']}")
            
            # Generate personalized email
            email_content = self.generate_personalized_email(contact['name'], contact['title'])
            
            if email_content:
                email_data = {
                    'name': contact['name'],
                    'email': contact['email'],
                    'title': contact['title'],
                    'generated_email': email_content,
                    'timestamp': datetime.now().isoformat(),
                    'status': 'generated'
                }
                generated_emails.append(email_data)
                
                # Save immediately after each generation
                if output_file:
                    self.save_email_to_json(email_data, output_file)
                
                logger.info(f"Successfully generated and saved email for {contact['name']}")
            else:
                logger.warning(f"Failed to generate email for {contact['name']}")
                
                # Save failure record
                if output_file:
                    failure_data = {
                        'name': contact['name'],
                        'email': contact['email'],
                        'title': contact['title'],
                        'generated_email': None,
                        'timestamp': datetime.now().isoformat(),
                        'status': 'failed'
                    }
                    self.save_email_to_json(failure_data, output_file)
            
            # Add delay to avoid API rate limits
            if i < len(contacts):
                time.sleep(delay)
        
        logger.info(f"Processing complete. Generated {len(generated_emails)} emails")
        return generated_emails
    
    def save_email_to_json(self, email_data: Dict, output_file: str):
        """
        Save a single email to JSON file (append mode)
        """
        try:
            # Read existing data if file exists
            if os.path.exists(output_file):
                with open(output_file, 'r', encoding='utf-8') as f:
                    try:
                        existing_data = json.load(f)
                        if not isinstance(existing_data, list):
                            existing_data = []
                    except json.JSONDecodeError:
                        existing_data = []
            else:
                existing_data = []
            
            # Add new email data
            existing_data.append(email_data)
            
            # Save updated data
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(existing_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Email saved to {output_file}")
            
        except Exception as e:
            logger.error(f"Error saving email to JSON: {str(e)}")
    
    def preview_single_email(self, name: str, title: str):
        """
        Generate and preview a single email for testing
        """
        logger.info(f"Generating preview email for {name}")
        email_content = self.generate_personalized_email(name, title)
        
        if email_content:
            print(f"\n{'='*60}")
            print(f"PREVIEW EMAIL FOR: {name}")
            if title:
                print(f"PAPER TITLE: {title}")
            print(f"{'='*60}")
            print(email_content)
            print(f"{'='*60}\n")
        else:
            print(f"Failed to generate preview email for {name}")
    
    def search_author_by_name_and_paper(self, author_name: str, paper_title: str, max_retries: int = 5) -> str:
        """
        Search for an author using Semantic Scholar API and generate a summary using OpenAI.
        
        Args:
            author_name (str): The name of the author to search for
            paper_title (str): Title of one of their papers for disambiguation
            max_retries (int): Maximum number of retry attempts for API requests
            
        Returns:
            str: A summary of the author based on their publications, or None if not found
        """
        
        # Semantic Scholar API endpoint
        base_url = "https://api.semanticscholar.org/graph/v1/author/search"
        
        # Parameters for the API request
        params = {
            'query': author_name,
            'fields': 'name,papers.title,papers.abstract,papers.year'
        }
        
        # Try the API request with retries
        data = None
        for attempt in range(max_retries):
            try:
                print(f"Attempt {attempt + 1} of {max_retries} for author search...")
                
                # Make the API request
                response = requests.get(base_url, params=params, timeout=30)
                response.raise_for_status()  # Raise an exception for bad status codes
                
                data = response.json()
                print(f"Successfully retrieved data for {author_name}")
                break  # Success, exit retry loop
                
            except requests.exceptions.RequestException as e:
                print(f"Attempt {attempt + 1} failed: {str(e)}")
                
                if attempt < max_retries - 1:  # Don't wait after the last attempt
                    # Exponential backoff with jitter
                    wait_time = (2 ** attempt) + random.uniform(0, 1)
                    print(f"Waiting {wait_time:.2f} seconds before retry...")
                    time.sleep(wait_time)
                else:
                    return f"Failed to retrieve data after {max_retries} attempts. Last error: {str(e)}"
            
            except json.JSONDecodeError as e:
                print(f"Attempt {attempt + 1} failed: JSON decode error - {str(e)}")
                
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) + random.uniform(0, 1)
                    print(f"Waiting {wait_time:.2f} seconds before retry...")
                    time.sleep(wait_time)
                else:
                    return f"Failed to parse JSON after {max_retries} attempts. Last error: {str(e)}"
        
        if data is None:
            return f"Failed to retrieve data for author '{author_name}' after {max_retries} attempts"
        
        try:
            # Find the correct author by matching paper title
            target_author = None
            for author in data.get('data', []):
                papers = author.get('papers', [])
                for paper in papers:
                    if paper.get('title') and paper_title.lower() in paper['title'].lower():
                        target_author = author
                        break
                if target_author:
                    break
            
            if not target_author:
                return f"Author '{author_name}' not found or no matching paper titled '{paper_title}'"
            
            # Generate summary using OpenAI
            summary = self.generate_author_summary_with_openai(target_author)
            return summary
            
        except Exception as e:
            return f"Unexpected error during author matching: {str(e)}"
    
    def generate_author_summary_with_openai(self, author_data: Dict) -> str:
        """
        Generate a summary of the author using OpenAI based on their publication data.
        
        Args:
            author_data (dict): Author data from Semantic Scholar API
            openai_api_key (str): OpenAI API key
            
        Returns:
            str: A formatted summary of the author generated by OpenAI
        """
        try:
            name = author_data.get('name', 'Unknown Author')
            papers = author_data.get('papers', [])
            
            if not papers:
                return f"{name} is a researcher with no papers found in the database."
            
            # Prepare paper information for OpenAI
            paper_info = []
            for paper in papers[:5]:  # Limit to first 10 papers to avoid token limits
                paper_entry = {
                    'title': paper.get('title', 'Untitled'),
                    'year': paper.get('year', 'Unknown year'),
                    'abstract': paper.get('abstract', 'No abstract available')[:500] + '...' if paper.get('abstract') and len(paper.get('abstract', '')) > 500 else paper.get('abstract', 'No abstract available')
                }
                paper_info.append(paper_entry)
            
            # Create prompt for OpenAI
            prompt = f"""
            Based on the following publication data for researcher {name}, please generate a concise 2-3 sentence summary of their research profile and expertise:

            Publications ({len(papers)} total, showing first {len(paper_info)}):
            """
            
            for i, paper in enumerate(paper_info, 1):
                prompt += f"\n{i}. Title: {paper['title']}\n   Year: {paper['year']}\n   Abstract: {paper['abstract']}\n"
            
            prompt += "\nPlease provide a brief summary focusing on their main research areas, contributions, and expertise based on these publications."
            
            # Generate summary using OpenAI
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that summarizes academic researchers based on their publications. Provide concise, informative summaries."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=200,
                temperature=0.6
            )
            
            summary = response.choices[0].message.content.strip()
            return summary
        
        except Exception as e:
            return f"Unexpected error during author matching: {str(e)}"

def main():
    """
    Main function to run the email generator
    """
    # Configuration
    API_KEY = "sk-2Z8rew5ZNOWrxoyERMlOBR3HWfMzzpCzgDkMRl91zxjovAEe"  # Replace with your actual API key
    BASE_URL = "https://api.nuwaapi.com/v1"  # Replace with your custom base URL (optional)
    CSV_FILE_PATH = "./icml2025_papers_filtered_by_email.csv"  # Replace with your CSV file path
    OUTPUT_FILE = CSV_FILE_PATH.replace('.csv', '.json')
    
    # Initialize the generator
    generator = ICMLEmailGenerator(API_KEY, BASE_URL)
    
    # Option 1: Preview a single email
    # print("Preview mode - generating sample email:")
    # generator.preview_single_email("Zhanpeng Zhou", "The Sharpness Disparity Principle")
    
    # Option 2: Process all contacts (uncomment to use)
    print("Processing all contacts...")
    generator.process_contacts(CSV_FILE_PATH, OUTPUT_FILE, delay=1.0)

if __name__ == "__main__":
    main()

# Example CSV format:
# name,email,title
# Dr. Jane Smith,jane.smith@university.edu,Deep Learning for Computer Vision
# Prof. John Doe,john.doe@institute.org,Reinforcement Learning in Robotics
# Dr. Alice Johnson,alice.johnson@research.edu,Natural Language Processing with Transformers