import pandas as pd
import re

def is_chinese_name(name):
    """
    Check if a name contains Chinese characters or follows Chinese naming patterns.
    
    Args:
        name (str): The name to check
    
    Returns:
        bool: True if the name appears to be Chinese, False otherwise
    """
    if pd.isna(name) or not isinstance(name, str):
        return False
    
    name = name.strip() # remove whitespace
    if not name:
        return False
    
    # remove the \n in the name
    name = name.replace('\n', '')
    
    # Check for Chinese characters (CJK Unified Ideographs)
    chinese_char_pattern = re.compile(r'[\u4e00-\u9fff]')
    if chinese_char_pattern.search(name):
        return True
    
    # Common Chinese surnames in English transliteration
    chinese_surnames = {
        'wang', 'li', 'zhang', 'liu', 'chen', 'yang', 'huang', 'zhao', 'wu', 'zhou',
        'xu', 'sun', 'ma', 'zhu', 'hu', 'guo', 'he', 'lin', 'luo', 'gao', 'zheng',
        'liang', 'xie', 'song', 'tang', 'xu', 'deng', 'han', 'feng', 'cao', 'peng',
        'zeng', 'xiao', 'tian', 'dong', 'pan', 'yuan', 'cai', 'jiang', 'yu', 'du',
        'ye', 'cheng', 'wei', 'ren', 'lu', 'yao', 'jin', 'qiu', 'fan', 'xia',
        'zhong', 'zou', 'tan', 'lu', 'wang', 'meng', 'qin', 'hou', 'jiang', 'yin',
        'xue', 'yan', 'duan', 'lei', 'long', 'shi', 'tao', 'he', 'gu', 'mao',
        'hao', 'fu', 'liao', 'xiong', 'shen', 'zhu', 'kang', 'jia', 'xiang', 'chang', 'lyu',
        'qu', 'zha', 'wan', 'qi', 'niu', 'su', 'yue', 'zhai', 'mi', 'tu', 'ding', 'geng',
        'gong', 'dai', 'yi', 'wen', 'ji', 'ouyang', 'bu', 'kong', 'min', 'si', 'shang', 'bian',
        'zuo', 'wai', 'ning', 'leng', 'bai', 'xin', 'yun', 'ge', 'zang', 'hong', 'zhuang', 'suo',
        'rao', 'ni', 'ruan', 'shin', 'chao', 'zhan', 'hua', 'fang', 'sui', 'shu', 'chi', 'qiang'
    }
    
    # Split name into parts and check if second part (surname) is Chinese
    name_parts = name.lower().replace('\n', '').split(' ')
    if name_parts and name_parts[-1] in chinese_surnames:
        return True
    
    return False

def is_chinese_email(email):
    """
    Check if an email contains Chinese characters.
    """
    if pd.isna(email) or not isinstance(email, str):
        return False
    
    email = email.strip()
    if not email:
        return False
    
    # if ended with 'edu.cn'
    if email.endswith('edu.cn'):
        return True
    
    return False

def filter_csv_by_chinese_names(input_file, output_file=None, filter_chinese_email=False):
    """
    Filter CSV file to remove rows where correspondence_author has a Chinese name.
    
    Args:
        input_file (str): Path to input CSV file
        output_file (str): Path to output CSV file (optional)
    
    Returns:
        pandas.DataFrame: Filtered dataframe
    """
    try:
        # Read the CSV file
        df = pd.read_csv(input_file)
        
        print(f"Original dataset shape: {df.shape}")
        print(f"Total rows: {len(df)}")
        
        # Check if correspondence_author column exists
        if 'correspondence_author' not in df.columns:
            print("Warning: 'correspondence_author' column not found in the CSV file.")
            print("Available columns:", df.columns.tolist())    
            return df

        # remove the column "first_author" "title" "pdf_url" "openreview_url", "paper_id"
        try:
            df = df.drop(columns=['first_author', 'pdf_url', 'openreview_url', 'paper_id'])
        except KeyError as e:
            print(f"Error: {e}")
            df = df.drop(columns=['first_author', 'pdf_url'])
        except Exception as e:
            print(f"Error: {e}")
            pass
        # remove the row where correspondence_author is empty
        df = df[df['correspondence_author'].notna()]
        # remove the repetition of the same correspondence_author
        df = df.drop_duplicates(subset=['correspondence_author'])
        # remove the '\n' in the correspondence_author
        df['correspondence_author'] = df['correspondence_author'].apply(lambda x: x.replace('\n', ' '))
        
        # Apply the filter - keep rows where correspondence_author is NOT Chinese
        # filtered_df = df[~df['correspondence_author'].apply(is_chinese_name) or ~df['correspondence_email'].apply(is_chinese_email)]
        if filter_chinese_email:
            filtered_df = df[~df['correspondence_author'].apply(is_chinese_name)][~df['correspondence_email'].apply(is_chinese_email)]
        else:
            filtered_df = df[~df['correspondence_email'].apply(is_chinese_email)][df['correspondence_author'].apply(is_chinese_name)]
        
        print(f"Filtered dataset shape: {filtered_df.shape}")
        print(f"Rows removed: {len(df) - len(filtered_df)}")
        
        # Save filtered data to new CSV if output file is specified
        if output_file:
            output_file = output_file.replace('.csv', f'{"overseas_chinese" if not filter_chinese_email else ""}.csv')
            filtered_df.to_csv(output_file, index=False)
            print(f"\nFiltered data saved to: {output_file}")
        
        return filtered_df
        
    except FileNotFoundError:
        print(f"Error: File '{input_file}' not found.")
        return None
    except Exception as e:
        print(f"Error processing file: {str(e)}")
        return None

# Example usage
if __name__ == "__main__":
    # Replace 'your_file.csv' with your actual file path
    input_csv = '../data/icml2025_papers.csv'
    output_csv = input_csv.replace('.csv', '_filtered_by_email.csv')
    
    # Filter the CSV file
    filtered_data = filter_csv_by_chinese_names(input_csv, output_csv)
    
    if filtered_data is not None:
        print("\nFirst 5 rows of filtered data:")
        print(filtered_data.head())
        
        print("\nCorrespondence authors in filtered data:")
        print(filtered_data['correspondence_author'].unique())
