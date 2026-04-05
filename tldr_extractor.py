#!/usr/bin/env python3
"""
TLDR Newsletter Extractor
Extracts posts from TLDR newsletter URLs using date range

Usage:
    # Single date extraction
    python tldr_extractor.py --start-date 02-03-2026
    
    # Date range extraction (batch)
    python tldr_extractor.py --start-date 02-03-2026 --end-date 02-07-2026
    
    # Custom output prefix
    python tldr_extractor.py --start-date 02-03-2026 -o my_posts
    
    # Custom save directory
    python tldr_extractor.py --start-date 02-03-2026 --end-date 02-07-2026 -d ./posts
    
    # Skip existing files (resume mode)
    python tldr_extractor.py --start-date 02-03-2026 --end-date 02-07-2026 -d ./posts -x
    
    # Use sample file instead of fetching
    python tldr_extractor.py --start-date 02-03-2026 --sample
    
Environment Variables:
    FIRECRAWL_API_KEY    Set this or create .env file with FIRECRAWL_API_KEY=your_key
"""

from firecrawl import Firecrawl
from datetime import datetime, timedelta
from dotenv import load_dotenv
import json
import os
import re
from typing import List, Dict, Optional

# Load environment variables from .env file
load_dotenv()

class TLDRFetcher:
    def __init__(self, api_key: str = None):
        # Get API key from env if not provided
        api_key = api_key or os.environ.get("FIRECRAWL_API_KEY")
        if not api_key:
            raise ValueError("FIRECRAWL_API_KEY not set. Please set it in .env file or environment variable.")
        self.app = Firecrawl(api_key=api_key)
    
    def fetch_url(self, url: str) -> str:
        """Fetch content from URL using Firecrawl."""
        try:
            # Add https:// if not present
            if not url.startswith('http'):
                url = f'https://{url}'
            
            data = self.app.scrape(
                url,
                only_main_content=False,
                max_age=172800000,
                parsers=["pdf"],
                formats=["markdown"]
            )
            
            # Return markdown content from Firecrawl response
            if hasattr(data, 'markdown') and data.markdown:
                return data.markdown
            elif isinstance(data, dict) and 'markdown' in data:
                return data['markdown']
            else:
                raise Exception("No markdown content found in Firecrawl response")
                
        except Exception as e:
            raise Exception(f"Failed to fetch URL {url} with Firecrawl: {e}")
    
    def extract_from_url(self, url: str) -> List[Dict]:
        """Extract posts directly from URL."""
        content = self.fetch_url(url)
        return self.extract_posts_from_markdown(content)
    
    def extract_from_sample_file(self, file_path: str) -> List[Dict]:
        """Extract posts from sample data file (Document object with .markdown field)."""
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract markdown content from the Document structure
        import re
        markdown_match = re.search(r'markdown="([^"]*)"', content, re.DOTALL)
        if markdown_match:
            markdown_content = markdown_match.group(1)
            # Unescape the markdown content
            markdown_content = markdown_content.replace('\\n', '\n').replace('\\"', '"')
            return self.extract_posts_from_markdown(markdown_content, source_url=file_path)
        
        return []
    
    def extract_posts_from_markdown(self, markdown_text: str, source_url: str = "") -> List[Dict]:
        """Extract posts from TLDR newsletter markdown content."""
        posts = []
        lines = markdown_text.split('\n')
        
        current_date = None
        current_category = None
        last_valid_category = None  # Track last valid category for posts without category
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # Extract date from title
            if line.startswith('# TLDR AI ') and len(line) > 9:
                date_str = line[9:].strip()
                # Convert to ISO format: 04-03-2026 -> 2026-04-03
                try:
                    parts = date_str.split('-')
                    if len(parts) == 3:
                        current_date = f"{parts[2]}-{parts[0]}-{parts[1]}"
                    else:
                        current_date = date_str
                except:
                    current_date = date_str
                continue
            
            # Extract category headers
            if line.startswith('### ') and len(line) > 4:
                current_category = line[4:].strip()
                last_valid_category = current_category
                continue
            
            # Extract post title and URL
            post_match = re.match(r'\[\*\*(.*?)\*\*\]\((.*?)\)', line)
            if post_match:
                full_title = post_match.group(1)
                url = post_match.group(2)
                
                # Extract read time from title
                read_time_match = re.search(r'\((\d+) minute read\)', full_title)
                read_time = f"{read_time_match.group(1)} minute read" if read_time_match else ""
                
                # Check if sponsor
                is_sponsor = '(Sponsor)' in full_title
                
                # Clean up title by removing read time and sponsor tag
                title = re.sub(r'\s*\(\d+ minute read\)', '', full_title)
                title = re.sub(r'\s*\(Sponsor\)', '', title)
                title = title.strip()
                
                # Look ahead for content
                content_lines = []
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    
                    # Stop conditions
                    if (next_line.startswith('### ') or 
                        next_line.startswith('# ') or 
                        re.match(r'\[\*\*(.*?)\*\*\]', next_line) or
                        next_line.startswith('🚀') or 
                        next_line.startswith('🧠') or 
                        next_line.startswith('👨‍💻') or 
                        next_line.startswith('🎁') or 
                        next_line.startswith('⚡️') or
                        next_line.startswith('## Get the most interesting')):
                        break
                    
                    # Skip empty lines and navigation elements
                    if (next_line and 
                        not next_line.startswith('[TLDR]') and 
                        not next_line.startswith('[Newsletters]') and
                        not next_line.startswith('[Advertise]') and
                        not next_line.startswith('Subscribe') and
                        not next_line.startswith('Join') and
                        not next_line.startswith('[Privacy]') and
                        not next_line.startswith('[Careers]') and
                        not next_line.startswith('##')):
                        content_lines.append(next_line)
                    
                    j += 1
                
                content = ' '.join(content_lines).strip()
                
                # Use last valid category if current category is None
                post_category = current_category if current_category else last_valid_category
                
                post = {
                    'date': current_date,
                    'category': post_category,
                    'title': title,
                    'url': url,
                    'content': content,
                    'read_time': read_time,
                    'is_sponsor': is_sponsor,
                    'source_url': source_url
                }
                
                posts.append(post)
        
        return posts

    def save_to_schema_format(self, posts: List[Dict], output_file: str):
        """Save posts in the format specified in schmemas_tldr.txt"""
        with open(output_file, 'w', encoding='utf-8') as f:
            for post in posts:
                f.write(f"date: {post['date']}\n")
                f.write(f"category: {post['category']}\n")
                f.write(f"post_title, post_url: [**{post['title']}**]({post['url']})\n")
                f.write(f"post_content: {post['content']}\n\n")

    def save_to_json(self, posts: List[Dict], output_file: str):
        """Save posts to JSON file."""
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(posts, f, indent=2, ensure_ascii=False)
    
    def extract_from_date_range(self, start_date: str, end_date: str, output_prefix: str, save_dir: str = ".", skip_existing: bool = False) -> None:
        """Extract posts from a date range, saving each day to separate file."""
        import os
        
        # Ensure save directory exists
        os.makedirs(save_dir, exist_ok=True)
        
        # Parse dates
        start = datetime.strptime(start_date, "%m-%d-%Y")
        end = datetime.strptime(end_date, "%m-%d-%Y")
        
        total_posts = 0
        total_days_with_posts = 0
        skipped_dates = []
        existing_skipped = []
        
        current = start
        while current <= end:
            date_str = current.strftime("%m-%d-%Y")
            iso_date = current.strftime("%Y-%m-%d")
            url = f"tldr.tech/ai/{date_str}"
            
            # Check if file already exists
            json_file = os.path.join(save_dir, f"{output_prefix}_{iso_date}.json")
            if skip_existing and os.path.exists(json_file):
                print(f"Skipping {date_str}... (already exists: {json_file})")
                existing_skipped.append(date_str)
                current += timedelta(days=1)
                continue
            
            print(f"Fetching {date_str}...", end=" ")
            
            try:
                content = self.fetch_url(url)
                posts = self.extract_posts_from_markdown(content, source_url=url)
                
                if posts:
                    # Save to separate file for this date
                    self.save_to_json(posts, json_file)
                    print(f"✓ {len(posts)} posts → {json_file}")
                    total_posts += len(posts)
                    total_days_with_posts += 1
                else:
                    print("⚠️  No posts (weekend/holiday)")
                    skipped_dates.append(date_str)
                    
            except Exception as e:
                print(f"✗ Error: {e}")
                skipped_dates.append(date_str)
            
            current += timedelta(days=1)
        
        # Summary
        print(f"\n📊 Summary:")
        print(f"   Total posts: {total_posts}")
        print(f"   Days with posts: {total_days_with_posts}")
        print(f"   Days skipped: {len(skipped_dates)}")
        if skipped_dates:
            print(f"   Skipped: {', '.join(skipped_dates)}")
        if existing_skipped:
            print(f"   Already exists (skipped): {len(existing_skipped)} days")
            print(f"   Dates: {', '.join(existing_skipped)}")


def main():
    """Main function for command line usage."""
    import argparse
    import os
    
    parser = argparse.ArgumentParser(description='TLDR Newsletter Post Extractor')
    parser.add_argument('--start-date', required=True, help='Start date for extraction (MM-DD-YYYY)')
    parser.add_argument('--end-date', help='End date for extraction (MM-DD-YYYY). If not provided, only extracts start-date.')
    parser.add_argument('--output-prefix', '-o', default='extracted_posts', 
                       help='Output file prefix (default: extracted_posts)')
    parser.add_argument('--save-dir', '-d', default='.', 
                       help='Directory to save JSON files (default: current directory)')
    parser.add_argument('--skip-existing', '-x', action='store_true',
                       help='Skip dates that already have JSON files')
    parser.add_argument('--preview', '-p', type=int, default=3,
                       help='Number of posts to preview (default: 3)')
    parser.add_argument('--debug', action='store_true',
                       help='Show debug information')
    parser.add_argument('--sample', '-s', action='store_true',
                       help='Use sample_data_crawled.txt instead of fetching URL')
    parser.add_argument('--api-key', '-k', default=None,
                       help='Firecrawl API key (defaults to FIRECRAWL_API_KEY env var or .env file)')
    
    args = parser.parse_args()
    
    # Ensure save directory exists
    os.makedirs(args.save_dir, exist_ok=True)
    
    try:
        fetcher = TLDRFetcher(api_key=args.api_key)
        
        if args.sample:
            print(f"Extracting posts from sample file: sample_data_crawled.txt")
            posts = fetcher.extract_from_sample_file('sample_data_crawled.txt')
            date_suffix = ""
            if posts and posts[0].get('date'):
                date_suffix = f"_{posts[0]['date']}"
            
            print(f"\n✓ Total extracted: {len(posts)} posts")
            
            # Save to JSON
            json_file = os.path.join(args.save_dir, f"{args.output_prefix}{date_suffix}.json")
            fetcher.save_to_json(posts, json_file)
            print(f"✓ Saved to {json_file}")
            
            # Show preview
            if args.preview > 0 and posts:
                print(f"\nFirst {min(args.preview, len(posts))} posts:")
                for i, post in enumerate(posts[:args.preview]):
                    print(f"\n{i+1}. {post['title']}")
                    print(f"   Category: {post['category']}")
                    print(f"   Date: {post['date']}")
                    if post.get('read_time'):
                        print(f"   Read time: {post['read_time']}")
                    if post.get('is_sponsor'):
                        print(f"   ⚠️  SPONSOR POST")
                    print(f"   Content: {post['content'][:100]}...")
            elif not posts:
                print("\n⚠️  No posts found in sample file.")
                
        elif args.end_date:
            # Date range mode - saves each day to separate file
            print(f"Batch extraction from {args.start_date} to {args.end_date}")
            fetcher.extract_from_date_range(
                args.start_date, 
                args.end_date, 
                args.output_prefix,
                save_dir=args.save_dir,
                skip_existing=args.skip_existing
            )
            
        else:
            # Single date mode (only start-date provided)
            print(f"Extracting posts from: {args.start_date}")
            url = f"tldr.tech/ai/{args.start_date}"
            
            # Always use input date for filename, even if no posts found
            date_suffix = f"_{datetime.strptime(args.start_date, '%m-%d-%Y').strftime('%Y-%m-%d')}"
            json_file = os.path.join(args.save_dir, f"{args.output_prefix}{date_suffix}.json")
            
            # Check if file already exists
            if args.skip_existing and os.path.exists(json_file):
                print(f"\n⏭️  Skipping (already exists: {json_file})")
                return 0
            
            if args.debug:
                content = fetcher.fetch_url(url)
                print(f"\n=== DEBUG: First 500 chars of fetched content ===")
                print(content[:500])
                print("=== END DEBUG ===\n")
            
            content = fetcher.fetch_url(url)
            posts = fetcher.extract_posts_from_markdown(content, source_url=url)
            
            print(f"\n✓ Total extracted: {len(posts)} posts")
            
            if args.debug and posts:
                print(f"\n=== DEBUG: First post structure ===")
                print(f"Post 1: {posts[0]}")
                print("=== END DEBUG ===\n")
            
            # Save to JSON
            fetcher.save_to_json(posts, json_file)
            print(f"✓ Saved to {json_file}")
            
            # Show preview
            if args.preview > 0 and posts:
                print(f"\nFirst {min(args.preview, len(posts))} posts:")
                for i, post in enumerate(posts[:args.preview]):
                    print(f"\n{i+1}. {post['title']}")
                    print(f"   Category: {post['category']}")
                    print(f"   Date: {post['date']}")
                    if post.get('read_time'):
                        print(f"   Read time: {post['read_time']}")
                    if post.get('is_sponsor'):
                        print(f"   ⚠️  SPONSOR POST")
                    print(f"   Content: {post['content'][:100]}...")
            elif not posts:
                print("\n⚠️  No posts (weekend/holiday).")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    main()
