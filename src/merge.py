import pandas as pd
import glob
import os
from pathlib import Path

def merge_csv_files(directory, output_file, file_pattern="*.csv"):
    """
    Merge multiple CSV files from a specific directory and remove duplicates based on correspondence_email or correspondence_author.
    
    Args:
        directory (str): Directory path containing CSV files
        output_file (str): Output file path for the merged CSV
        file_pattern (str): File pattern to match CSV files (default: "*.csv")
    """
    
    # Ensure directory exists
    if not os.path.exists(directory):
        print(f"Error: Directory '{directory}' does not exist.")
        return
    
    # Find all CSV files in the specified directory
    search_pattern = os.path.join(directory, file_pattern)
    csv_files = glob.glob(search_pattern)
    
    if not csv_files:
        print(f"No CSV files found in directory: {directory}")
        return
    
    print(f"Found {len(csv_files)} CSV files in '{directory}':")
    for file in csv_files:
        print(f"  - {os.path.basename(file)}")
    
    # Read and concatenate all CSV files
    dataframes = []
    
    for file in csv_files:
        try:
            df = pd.read_csv(file)
            
            # Check if required columns exist
            required_columns = ['title', 'correspondence_author', 'correspondence_email']
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                print(f"Warning: {file} is missing columns: {missing_columns}")
                continue
            
            # Add source file information (optional)
            df['source_file'] = os.path.basename(file)
            dataframes.append(df)
            print(f"  Loaded {len(df)} rows from {os.path.basename(file)}")
            
        except Exception as e:
            print(f"Error reading {file}: {str(e)}")
            continue
    
    if not dataframes:
        print("No valid CSV files could be processed.")
        return
    
    # Concatenate all dataframes
    merged_df = pd.concat(dataframes, ignore_index=True)
    print(f"\nTotal rows after merging: {len(merged_df)}")
    
    # Remove duplicates based on correspondence_email or correspondence_author
    # First, let's handle rows with missing values
    initial_count = len(merged_df)
    
    # Remove rows where both correspondence_email and correspondence_author are missing
    merged_df = merged_df.dropna(subset=['correspondence_email', 'correspondence_author'], how='all')
    
    # Remove duplicates based on correspondence_email (keeping first occurrence)
    # Only consider rows where correspondence_email is not null
    email_mask = merged_df['correspondence_email'].notna()
    email_duplicates = merged_df[email_mask].duplicated(subset=['correspondence_email'], keep='first')
    
    # Remove duplicates based on correspondence_author (keeping first occurrence)
    # Only consider rows where correspondence_author is not null and not already marked as email duplicate
    author_mask = merged_df['correspondence_author'].notna()
    remaining_after_email = ~(email_mask & email_duplicates)
    author_duplicates = merged_df[author_mask & remaining_after_email].duplicated(subset=['correspondence_author'], keep='first')
    
    # Combine the duplicate masks
    all_duplicates = (email_mask & email_duplicates) | (author_mask & remaining_after_email & author_duplicates)
    
    # Remove duplicates
    merged_df = merged_df[~all_duplicates]
    
    final_count = len(merged_df)
    duplicates_removed = initial_count - final_count
    
    print(f"Duplicates removed: {duplicates_removed}")
    print(f"Final row count: {final_count}")
    
    # Sort by title for better organization
    merged_df = merged_df.sort_values('title').reset_index(drop=True)
    
    # Save the merged and deduplicated data
    try:
        # Remove the source_file column before saving (optional)
        output_df = merged_df.drop('source_file', axis=1, errors='ignore')
        output_df.to_csv(output_file, index=False)
        print(f"\nMerged data saved to: {output_file}")
        
        # Display summary statistics
        print("\nSummary:")
        print(f"  Total unique titles: {output_df['title'].nunique()}")
        print(f"  Total unique correspondence authors: {output_df['correspondence_author'].nunique()}")
        print(f"  Total unique correspondence emails: {output_df['correspondence_email'].nunique()}")
        
    except Exception as e:
        print(f"Error saving file: {str(e)}")

def display_sample_data(file_path, n=5):
    """Display first n rows of the merged file"""
    try:
        df = pd.read_csv(file_path)
        print(f"\nFirst {n} rows of merged data:")
        print(df.head(n).to_string())
    except Exception as e:
        print(f"Error reading file for preview: {str(e)}")

# Example usage
if __name__ == "__main__":
    # Configuration
    directory = "../data"  # Change this to your directory path
    file_pattern = "*_overseas_chinese.csv"  # Optional: change to match specific files like "data_*.csv"
    output_file = os.path.join(directory, f"merged{file_pattern.split('*')[1]}")
    
    # You can also specify different patterns:
    # file_pattern = "data_*.csv"  # For files like data_1.csv, data_2.csv, etc.
    # file_pattern = "*_results.csv"  # For files ending with "_results.csv"
    
    print("CSV File Merger and Duplicate Remover")
    print("=" * 40)
    
    # Merge the files
    merge_csv_files(directory, output_file, file_pattern)
    
    # Display sample of merged data
    if os.path.exists(output_file):
        display_sample_data(output_file)
    
    print("\nProcess completed!")