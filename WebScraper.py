"""
Web Scraper - Professional Data Extraction Tool
Extract data from websites, monitor changes, and send alerts
Author: Python Learning Project
"""

import re
import requests
from bs4 import BeautifulSoup
import json
import csv
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import os
import sys
import argparse
from typing import Dict, List, Optional


class WebScraper:
    """Professional web scraper with multiple features"""
    
    def __init__(self, config_file: str = "scraper_config.json"):
        """
        Initialize the web scraper
        
        Args:
            config_file: JSON file containing scraper configuration
        """
        self.config_file = config_file
        self.config = self.load_config()
        self.results = []
        self.previous_data = {}
        
    def load_config(self) -> Dict:
        """Load scraper configuration from JSON file"""
        default_config = {
            "targets": [
                {
                    "name": "Example News Site",
                    "url": "https://example.com/news",
                    "selectors": {
                        "title": "h2",
                        "description": ".description",
                        "price": ".price"
                    },
                    "type": "static"
                }
            ],
            "email_settings": {
                "enabled": False,
                "smtp_server": "smtp.gmail.com",
                "smtp_port": 587,
                "sender_email": "your_email@gmail.com",
                "sender_password": "your_password",
                "recipient_email": "recipient@gmail.com"
            },
            "scrape_interval": 3600,
            "output_format": "json"
        }
        
        if not os.path.exists(self.config_file):
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=2)
            print(f"✅ Created default config file: {self.config_file}")
            return default_config
        
        with open(self.config_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def scrape_static_site(self, url: str, selectors: Dict) -> Dict:
        """
        Scrape static website using BeautifulSoup
        
        Args:
            url: Website URL to scrape
            selectors: CSS selectors for data extraction
            
        Returns:
            Dictionary of scraped data
        """
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            data = {}
            for key, selector in selectors.items():
                elements = soup.select(selector)
                if elements:
                    if len(elements) == 1:
                        data[key] = elements[0].get_text(strip=True)
                    else:
                        data[key] = [elem.get_text(strip=True) for elem in elements]
                else:
                    data[key] = None
            
            data['url'] = url
            data['timestamp'] = datetime.now().isoformat()
            
            return data
            
        except requests.RequestException as e:
            print(f"❌ Error scraping {url}: {e}")
            return None
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return None
    
    def scrape_product_price(self, url: str, price_selector: str) -> Optional[float]:
        """
        Specialized function for scraping product prices
        
        Args:
            url: Product URL
            price_selector: CSS selector for price element
            
        Returns:
            Price as float or None
        """
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            price_element = soup.select_one(price_selector)
            
            if price_element:
                price_text = price_element.get_text(strip=True)
                # Strip currency symbols and whitespace before matching
                price_text = re.sub(r'[^\d.,]', ' ', price_text).strip()
                # Match a proper number: must have at least one digit before optional decimal
                price_match = re.search(r'\d[\d,]*\.?\d*', price_text)
                if price_match:
                    cleaned = price_match.group().replace(',', '').strip('.')
                    if cleaned:  # Guard against empty string after cleanup
                        price = float(cleaned)
                        return price
            
            return None
            
        except Exception as e:
            print(f"❌ Error scraping price: {e}")
            return None
    
    def scrape_job_listings(self, url: str, job_selectors: Dict) -> List[Dict]:
        """
        Scrape job listings from career pages
        
        Args:
            url: Job board URL
            job_selectors: Selectors for job title, company, location, etc.
            
        Returns:
            List of job dictionaries
        """
        jobs = []
        
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            job_cards = soup.select(job_selectors.get('container', 'div.job'))
            
            for card in job_cards:
                job = {}
                
                if 'title' in job_selectors:
                    title_elem = card.select_one(job_selectors['title'])
                    job['title'] = title_elem.get_text(strip=True) if title_elem else 'N/A'
                
                if 'company' in job_selectors:
                    company_elem = card.select_one(job_selectors['company'])
                    job['company'] = company_elem.get_text(strip=True) if company_elem else 'N/A'
                
                if 'location' in job_selectors:
                    location_elem = card.select_one(job_selectors['location'])
                    job['location'] = location_elem.get_text(strip=True) if location_elem else 'N/A'
                
                if 'link' in job_selectors:
                    link_elem = card.select_one(job_selectors['link'])
                    if link_elem and link_elem.get('href'):
                        job['link'] = link_elem['href']
                        if not job['link'].startswith('http'):
                            job['link'] = url.rstrip('/') + '/' + job['link'].lstrip('/')
                
                job['scraped_date'] = datetime.now().isoformat()
                jobs.append(job)
            
            return jobs
            
        except Exception as e:
            print(f"❌ Error scraping jobs: {e}")
            return []
    
    def monitor_price_drop(self, url: str, price_selector: str, target_price: float, email_config: Dict) -> None:
        """
        Monitor product price and send alert when price drops below target
        
        Args:
            url: Product URL
            price_selector: CSS selector for price
            target_price: Price threshold for alert
            email_config: Email configuration
        """
        print(f"\n🔍 Monitoring price for: {url}")
        print(f"🎯 Target price: ₹{target_price}")
        
        previous_price_file = "previous_price.json"
        
        # FIX: Load all stored prices instead of just one URL's value
        all_prices = {}
        if os.path.exists(previous_price_file):
            with open(previous_price_file, 'r') as f:
                all_prices = json.load(f)
        previous_price = all_prices.get(url)
        
        current_price = self.scrape_product_price(url, price_selector)
        
        if current_price:
            print(f"💰 Current price: ₹{current_price}")
            
            if previous_price:
                change = current_price - previous_price
                if change < 0:
                    print(f"📉 Price dropped by ₹{abs(change):.2f}")
                elif change > 0:
                    print(f"📈 Price increased by ₹{change:.2f}")
            
            if current_price <= target_price:
                print(f"🎉 PRICE ALERT! Price is now ₹{current_price} (below ₹{target_price})")
                if email_config.get('enabled'):
                    self.send_price_alert_email(url, current_price, target_price, email_config)
            else:
                print(f"💰 Price is above target. Need ₹{target_price} or lower.")
            
            # FIX: Merge current URL's price into all stored prices
            all_prices[url] = current_price
            with open(previous_price_file, 'w') as f:
                json.dump(all_prices, f)
        else:
            print("❌ Could not fetch price")
    
    def send_price_alert_email(self, url: str, current_price: float, target_price: float, email_config: Dict) -> bool:
        """
        Send price alert email
        
        Args:
            url: Product URL
            current_price: Current price
            target_price: Target price
            email_config: Email configuration
            
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            subject = f"🎉 Price Alert! Item dropped to ₹{current_price}"
            
            body = f"""
            Price Alert!
            
            Product: {url}
            Current Price: ₹{current_price}
            Target Price: ₹{target_price}
            
            Check it out here: {url}
            
            Scraped at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            
            msg = MIMEMultipart()
            msg['From'] = email_config['sender_email']
            msg['To'] = email_config['recipient_email']
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(email_config['smtp_server'], email_config['smtp_port'])
            server.starttls()
            server.login(email_config['sender_email'], email_config['sender_password'])
            server.send_message(msg)
            server.quit()
            
            print("✅ Price alert email sent!")
            return True
            
        except Exception as e:
            print(f"❌ Failed to send email: {e}")
            return False
    
    def scrape_news_headlines(self, news_url: str, headline_selector: str, limit: int = 10) -> List[str]:
        """
        Scrape news headlines from a website
        
        Args:
            news_url: News website URL
            headline_selector: CSS selector for headlines
            limit: Maximum number of headlines to return
            
        Returns:
            List of headlines
        """
        headlines = []
        
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(news_url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            headline_elements = soup.select(headline_selector)[:limit]
            
            for elem in headline_elements:
                headline = elem.get_text(strip=True)
                if headline:
                    headlines.append(headline)
            
            return headlines
            
        except Exception as e:
            print(f"❌ Error scraping news: {e}")
            return []
    
    def save_results(self, data, format: str = "json", filename: str = None) -> None:
        """
        Save scraped results to file.
        Accepts List[Dict] or List[str].
        
        Args:
            data: Data to save
            format: Output format (json, csv)
            filename: Output filename
        """
        if not data:
            print("❌ No data to save")
            return

        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"scraped_data_{timestamp}.{format}"
        
        if format == "json":
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"✅ Saved to {filename}")
        
        elif format == "csv":
            # FIX: Handle List[str] (e.g. headlines) by converting to List[Dict]
            if data and isinstance(data[0], str):
                data = [{"value": item} for item in data]

            if data and isinstance(data[0], dict):
                keys = data[0].keys()
                with open(filename, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=keys)
                    writer.writeheader()
                    writer.writerows(data)
                print(f"✅ Saved to {filename}")
            else:
                print("❌ Cannot save to CSV: Data format not supported")
    
    def run_price_monitor(self):
        """Run continuous price monitoring"""
        print("\n" + "="*60)
        print("💰 PRICE MONITOR MODE")
        print("="*60)
        
        url = input("\nEnter product URL: ").strip()
        selector = input("Enter price CSS selector: ").strip()
        
        try:
            target = float(input("Enter target price: ").strip())
        except ValueError:
            print("❌ Invalid price")
            return
        
        email_config = self.config.get('email_settings', {})
        enable_email = input("Enable email alerts? (y/n): ").lower() == 'y'
        email_config['enabled'] = enable_email
        
        if enable_email:
            email_config['sender_email'] = input("Your email: ").strip()
            email_config['sender_password'] = input("Email password: ").strip()
            email_config['recipient_email'] = input("Recipient email: ").strip()
        
        # FIX: Wrap interval input in try/except to handle invalid input
        try:
            interval = int(input("Check interval (seconds, default 3600): ").strip() or "3600")
        except ValueError:
            print("⚠️ Invalid interval, using default: 3600 seconds")
            interval = 3600
        
        print("\n🚀 Starting price monitor...")
        print(f"Will check every {interval} seconds")
        print("Press Ctrl+C to stop\n")
        
        try:
            while True:
                self.monitor_price_drop(url, selector, target, email_config)
                print(f"\n⏰ Next check in {interval} seconds...\n")
                time.sleep(interval)
        except KeyboardInterrupt:
            print("\n\n✅ Monitoring stopped")
    
    def run_job_scraper(self):
        """Run job listing scraper"""
        print("\n" + "="*60)
        print("💼 JOB LISTING SCRAPER")
        print("="*60)
        
        url = input("\nEnter job board URL: ").strip()
        
        print("\nEnter CSS selectors:")
        container = input("Job container selector: ").strip()
        title = input("Job title selector: ").strip()
        company = input("Company selector (optional): ").strip()
        location = input("Location selector (optional): ").strip()
        link = input("Job link selector (optional): ").strip()
        
        job_selectors = {
            'container': container,
            'title': title
        }
        
        if company:
            job_selectors['company'] = company
        if location:
            job_selectors['location'] = location
        if link:
            job_selectors['link'] = link
        
        print("\n🔍 Scraping job listings...")
        jobs = self.scrape_job_listings(url, job_selectors)
        
        if jobs:
            print(f"\n✅ Found {len(jobs)} jobs")
            
            for idx, job in enumerate(jobs, 1):
                print(f"\n{idx}. {job.get('title', 'N/A')}")
                print(f"   Company: {job.get('company', 'N/A')}")
                print(f"   Location: {job.get('location', 'N/A')}")
                if 'link' in job:
                    print(f"   Apply: {job['link']}")
            
            save = input("\nSave results? (y/n): ").lower()
            if save == 'y':
                format = input("Format (json/csv): ").lower()
                self.save_results(jobs, format)
        else:
            print("❌ No jobs found")
    
    def run_news_scraper(self):
        """Run news headline scraper"""
        print("\n" + "="*60)
        print("📰 NEWS HEADLINE SCRAPER")
        print("="*60)
        
        url = input("\nEnter news website URL: ").strip()
        selector = input("Enter headline CSS selector: ").strip()
        
        try:
            limit = int(input("Number of headlines (default 10): ") or "10")
        except ValueError:
            limit = 10
        
        print("\n🔍 Scraping headlines...")
        headlines = self.scrape_news_headlines(url, selector, limit)
        
        if headlines:
            print(f"\n✅ Found {len(headlines)} headlines:\n")
            for idx, headline in enumerate(headlines, 1):
                print(f"{idx}. {headline}")
            
            save = input("\nSave results? (y/n): ").lower()
            if save == 'y':
                format = input("Format (json/csv): ").lower()
                self.save_results(headlines, format)
        else:
            print("❌ No headlines found")
    
    def run_custom_scraper(self):
        """Run custom website scraper"""
        print("\n" + "="*60)
        print("🔧 CUSTOM WEBSITE SCRAPER")
        print("="*60)
        
        url = input("\nEnter website URL: ").strip()
        
        print("\nEnter CSS selectors for data extraction:")
        selectors = {}
        
        while True:
            key = input("Data name (or 'done' to finish): ").strip()
            if key.lower() == 'done':
                break
            if key:
                selector = input(f"CSS selector for '{key}': ").strip()
                if selector:
                    selectors[key] = selector
        
        if not selectors:
            print("❌ No selectors provided")
            return
        
        print("\n🔍 Scraping data...")
        data = self.scrape_static_site(url, selectors)
        
        if data:
            print(f"\n✅ Scraped data:\n")
            for key, value in data.items():
                print(f"  {key}: {value}")
            
            save = input("\nSave results? (y/n): ").lower()
            if save == 'y':
                format = input("Format (json/csv): ").lower()
                self.save_results([data], format)
        else:
            print("❌ Failed to scrape data")

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Professional Web Scraper')
    parser.add_argument('--config', default='scraper_config.json', help='Config file path')
    parser.add_argument('--mode', choices=['price', 'jobs', 'news', 'custom', 'interactive'], 
                       default='interactive', help='Scraping mode')
    
    args = parser.parse_args()
    
    scraper = WebScraper(args.config)
    
    print("\n" + "="*60)
    print("🌐 PROFESSIONAL WEB SCRAPER")
    print("="*60)
    
    if args.mode == 'interactive':
        while True:
            print("\n📌 MAIN MENU")
            print("="*40)
            print("1. 💰 Price Monitor (Track product prices)")
            print("2. 💼 Job Scraper (Extract job listings)")
            print("3. 📰 News Scraper (Get headlines)")
            print("4. 🔧 Custom Scraper (Any website)")
            print("5. 🚪 Exit")
            print("="*40)
            
            choice = input("\n👉 Enter your choice (1-5): ").strip()
            
            if choice == '1':
                scraper.run_price_monitor()
            elif choice == '2':
                scraper.run_job_scraper()
            elif choice == '3':
                scraper.run_news_scraper()
            elif choice == '4':
                scraper.run_custom_scraper()
            elif choice == '5':
                print("\n👋 Thanks for using Web Scraper!")
                break
            else:
                print("❌ Invalid choice")
    
    elif args.mode == 'price':
        scraper.run_price_monitor()
    elif args.mode == 'jobs':
        scraper.run_job_scraper()
    elif args.mode == 'news':
        scraper.run_news_scraper()
    elif args.mode == 'custom':
        scraper.run_custom_scraper()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Operation cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)