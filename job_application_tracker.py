"""
Job Application Tracker using Gmail API
Tracks job applications by identifying automated reply emails

Requirements:
pip install --upgrade google-api-python-client google-auth-httplib2 google-auth-oauthlib
"""

import os
import pickle
from datetime import datetime, timedelta
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import base64
import re
from collections import defaultdict
import json

# Gmail API scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

class JobApplicationTracker:
    def __init__(self):
        self.service = None
        self.applications = []
        
    def authenticate(self, credentials_file='credentials.json', token_file='token.pickle'):
        """Authenticate with Gmail API. Use credentials1.json + token1.pickle for second account."""
        creds = None
        
        if os.path.exists(token_file):
            with open(token_file, 'rb') as token:
                creds = pickle.load(token)
        
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
                creds = flow.run_local_server(port=0)
            
            with open(token_file, 'wb') as token:
                pickle.dump(creds, token)
        
        self.service = build('gmail', 'v1', credentials=creds)
        print(f"✓ Successfully authenticated with Gmail API ({credentials_file})")
    
    def build_search_query(self, days_back=90, older_than_days=None):
        """
        Build EXTENSIVE Gmail search query for job application automated replies
        50+ IDENTIFIERS - Catches everything possible
        WITH EXCLUSIONS - Filters out job alerts, profile views, OTPs, etc.
        older_than_days: if set, search window is (older_than_days, days_back) days ago
        """
        # Date filter: window "older_than_days to days_back ago" or just "last days_back"
        if older_than_days is not None:
            date_filter = f"older_than:{older_than_days}d newer_than:{days_back}d"
        else:
            date_filter = f"newer_than:{days_back}d"
        
        # EXTENSIVE LIST OF IDENTIFIERS - 50+ PATTERNS
        
        # Subject line patterns - 35+ variations
        subject_patterns = [
            # Primary confirmations
            "application received",
            "application confirmation",
            "received your application",
            "thank you for applying",
            "thanks for applying",
            "application submitted",
            "successfully submitted",
            "submission successful",
            "submission confirmed",
            
            # Your application variations
            "your application",
            "your application has been",
            "your application to",
            "your application for",
            "we have received your application",
            "we received your application",
            
            # Confirmation variations
            "confirmation of application",
            "application acknowledgment",
            "acknowledgment of application",
            "application receipt",
            "receipt of application",
            "submission received",
            
            # Application for/to patterns
            "application for",
            "application to",
            "applied to",
            "applied for",
            "applying to",
            "applying for",
            
            # Re: and subject prefixes
            "re: application",
            "fwd: application",
            "RE: your application",
            
            # Status updates
            "application status",
            "status of your application",
            "application in review",
            "under review",
            "reviewing your application",
            
            # Job-specific
            "job application",
            "position application",
            "role application",
            "employment application",
            "career application",
            "opportunity application",
            
            # Submission variations
            "submitted application",
            "application form submitted",
            "form submission",
            "successfully applied",
            
            # Thank you variations
            "thank you for your interest",
            "thanks for your interest",
            "thank you for your application",
            "appreciate your application",
            
            # Confirmation codes/numbers
            "confirmation number",
            "application number",
            "reference number",
            "applicant id",
        ]
        
        # Sender patterns - 40+ variations
        sender_patterns = [
            # No-reply variations
            "noreply",
            "no-reply",
            "donotreply",
            "do-not-reply",
            "do_not_reply",
            "no_reply",
            "noreply@",
            "no-reply@",
            
            # Automated/Auto variations
            "automated",
            "auto-reply",
            "autoreply",
            "automatic",
            "automation",
            
            # Career/Job related
            "careers",
            "career",
            "jobs",
            "job",
            "talent",
            "talents",
            "recruitment",
            "recruiting",
            "recruiter",
            "hire",
            "hiring",
            
            # HR and People
            "hr",
            "humanresources",
            "human-resources",
            "people",
            "peopleteam",
            
            # Application/Applicant
            "applicant",
            "applicants",
            "application",
            "applications",
            "apply",
            
            # ATS platforms (major)
            "greenhouse",
            "lever",
            "workday",
            "taleo",
            "icims",
            "successfactors",
            "smartrecruiters",
            "jobvite",
            "bamboohr",
            "ultipro",
            "cornerstone",
            
            # Job boards
            "linkedin",
            "indeed",
            "glassdoor",
            "ziprecruiter",
            "monster",
            "careerbuilder",
            "dice",
            "simplyhired",
            
            # Other recruitment tools
            "workable",
            "jazzhr",
            "recruitee",
            "breezy",
            "ashbyhq",
            "fountain",
            
            # Generic systems
            "ats",
            "hris",
            "talentacquisition",
            "talent-acquisition",
            "staffing",
            "employment",
            "onboarding",
            "notifications",
            "notification",
        ]
        
        # EXCLUSION PATTERNS - What NOT to include
        exclusion_patterns = [
            # LinkedIn marketing
            "profile view",
            "viewed your profile",
            "job alert",
            "jobs alert",
            "recommended jobs",
            "jobs you might like",
            "new jobs",
            "job matches",
            "profile matches",
            "actively recruiting",
            "just messaged you",
            "sent you a message",
            
            # OTP and verification
            "OTP",
            "one-time password",
            "verification code",
            "security code",
            
            # Surveys (unless application-related)
            "survey",
            "feedback request",
            "take our survey",
            
            # Marketing/Promotions
            "master AI tools",
            "hit your goals",
            "career advice",
            "job search tips",
            "premium",
            "upgrade",
            "special offer",
            "newsletter",
            
            # Financial
            "cash bonus",
            "earn up to",
            "eligible to earn",
            "statement",
            "balance",
            
            # Academic
            "manuscript",
            "paper submitted",
            
            # Match services
            "match.indeed",
        ]
        
        # Build the query
        # Combine subject patterns with OR
        subject_query = " OR ".join([f'subject:"{pattern}"' for pattern in subject_patterns])
        
        # Combine sender patterns with OR
        sender_query = " OR ".join([f'from:{pattern}' for pattern in sender_patterns])
        
        # Build exclusions with NOT operator (-)
        exclusion_query = " ".join([f'-subject:"{pattern}"' for pattern in exclusion_patterns])
        
        # Final query: (subject patterns) OR (sender patterns) AND NOT (exclusions) AND date filter
        query = f"({subject_query}) OR ({sender_query}) {exclusion_query} {date_filter}"
        
        return query
    
    def get_message_details(self, msg_id):
        """Get detailed information about a message"""
        try:
            message = self.service.users().messages().get(
                userId='me', 
                id=msg_id,
                format='full'
            ).execute()
            
            headers = message['payload']['headers']
            
            # Extract headers
            subject = next((h['value'] for h in headers if h['name'].lower() == 'subject'), 'No Subject')
            from_email = next((h['value'] for h in headers if h['name'].lower() == 'from'), 'Unknown')
            date = next((h['value'] for h in headers if h['name'].lower() == 'date'), 'Unknown')
            to_email = next((h['value'] for h in headers if h['name'].lower() == 'to'), 'Unknown')
            
            # Get email body
            body = self.get_message_body(message)
            
            # Extract company name from sender or subject
            company = self.extract_company_name(from_email, subject)
            
            # Extract job title if possible
            job_title = self.extract_job_title(subject, body)
            
            return {
                'id': msg_id,
                'subject': subject,
                'from': from_email,
                'to': to_email,
                'date': date,
                'company': company,
                'job_title': job_title,
                'snippet': message.get('snippet', ''),
                'body_preview': body[:1000] if body else ''
            }
        except Exception as e:
            print(f"Error getting message {msg_id}: {e}")
            return None
    
    def get_message_body(self, message):
        """Extract message body from Gmail message"""
        try:
            if 'parts' in message['payload']:
                parts = message['payload']['parts']
                for part in parts:
                    if part['mimeType'] == 'text/plain':
                        if 'data' in part['body']:
                            return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                    elif part['mimeType'] == 'text/html':
                        if 'data' in part['body']:
                            return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
            else:
                if 'body' in message['payload'] and 'data' in message['payload']['body']:
                    return base64.urlsafe_b64decode(message['payload']['body']['data']).decode('utf-8')
        except Exception as e:
            print(f"Error extracting body: {e}")
        return ""
    
    def extract_company_name(self, from_email, subject):
        """Extract company name from email address or subject"""
        # Try to extract from email domain
        email_match = re.search(r'@([^.]+)', from_email)
        if email_match:
            domain = email_match.group(1)
            # Clean up common domains
            if domain.lower() not in ['gmail', 'yahoo', 'outlook', 'hotmail', 'greenhouse', 'lever', 'workday']:
                return domain.capitalize()
        
        # Try to extract from subject line
        subject_match = re.search(r'at\s+([A-Z][A-Za-z\s&]+?)(?:\s+[-|]|\s*$)', subject)
        if subject_match:
            return subject_match.group(1).strip()
        
        return "Unknown Company"
    
    def extract_job_title(self, subject, body):
        """Extract job title from subject or body"""
        # Common patterns in subject lines
        patterns = [
            r'for\s+(?:the\s+)?([A-Z][A-Za-z\s\-/]+?)(?:\s+position|\s+role|\s+at|\s*$)',
            r'position:\s*([A-Z][A-Za-z\s\-/]+?)(?:\s+at|\s*$)',
            r'role:\s*([A-Z][A-Za-z\s\-/]+?)(?:\s+at|\s*$)',
            r'Application\s+for\s+([A-Z][A-Za-z\s\-/]+?)(?:\s+at|\s*$)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, subject)
            if match:
                title = match.group(1).strip()
                if len(title) > 5 and len(title) < 100:  # Reasonable length
                    return title
        
        return "Unknown Position"
    
    def is_automated_reply(self, message_details):
        """
        Additional validation to confirm this is an automated reply
        Returns confidence score (0-100)
        LOWERED THRESHOLDS - Catches more emails
        EXTENSIVE EXCLUSIONS - Filters out non-application emails
        """
        score = 0
        subject = message_details['subject'].lower()
        from_email = message_details['from'].lower()
        body = message_details['body_preview'].lower()
        
        # ===== EXCLUSION FILTERS - REJECT THESE IMMEDIATELY =====
        
        # LinkedIn Profile & Engagement (NOT applications)
        linkedin_exclusions = [
            'profile view', 'viewed your profile', 'who viewed your profile',
            'people are looking at your profile', 'someone viewed',
            'profile views', 'views on your profile',
            'just messaged you', 'sent you a message', 'new message from',
            'you have a new message', 'commented on', 'liked your',
            'endorsed you', 'congratulated you',
        ]
        
        # Job Alerts & Recommendations (NOT applications)
        job_alert_exclusions = [
            'job alert', 'jobs alert', 'new jobs', 'recommended jobs',
            'jobs you might like', 'jobs like', 'jobs for you',
            'job recommendations', 'recommended for you',
            'jobs matching', 'matching jobs', 'similar jobs',
            'job matches', 'profile matches', 'match for',
            'opportunities for you', 'new opportunities',
            'jobs posted', 'new job posted', 'just posted',
            'actively recruiting', 'now hiring', 'companies hiring',
            'openings at', 'be the first to apply',
        ]
        
        # LinkedIn Specific Marketing
        linkedin_marketing_exclusions = [
            'weekly job', 'daily job', 'job digest',
            'trending jobs', 'top jobs', 'featured jobs',
            'apply now', 'quick apply to', 'easy apply to these',
            'jobs are waiting', 'don\'t miss out',
        ]
        
        # OTP & Verification Codes (NOT applications)
        otp_exclusions = [
            'otp', 'one-time password', 'verification code',
            'security code', 'confirm your', 'verify your',
            'authentication code', 'login code', 'access code',
            'your code is', 'code:', 'pin:', 'passcode',
        ]
        
        # Surveys & Feedback (unless explicitly about application status)
        survey_exclusions = [
            'survey', 'feedback', 'take our survey',
            'share your thoughts', 'tell us what you think',
            'your opinion', 'quick survey', 'questionnaire',
            'how did we do', 'rate your experience',
        ]
        
        # Promotions & Marketing
        promotion_exclusions = [
            'master ai tools', 'hit your goals', 'achieve your goals',
            'career advice', 'job search tips', 'resume tips',
            'interview tips', 'career tips', 'professional development',
            'learn how to', 'improve your', 'boost your',
            'upgrade your', 'premium', 'go premium',
            'special offer', 'limited time', 'don\'t miss',
            'exclusive', 'discount', 'save ', 'free trial',
            'webinar', 'workshop', 'training', 'course',
            'newsletter', 'weekly update', 'monthly update',
        ]
        
        # Banking & Financial (NOT job applications!)
        financial_exclusions = [
            'cash bonus', 'earn up to', 'eligible to earn',
            'bonus of', 'reward', 'cashback', 'cash back',
            'statement', 'balance', 'transaction', 'payment',
            'account', 'credit', 'debit', 'bank',
        ]
        
        # Indeed Specific Marketing
        indeed_exclusions = [
            'match.indeed.com', 'resume searches',
            'employers found you', 'companies viewed',
            'indeed.com/r/', 'indeed career', 'indeed hiring',
        ]
        
        # Academic/Research (manuscript, papers, etc.)
        academic_exclusions = [
            'manuscript', 'paper submitted', 'submission to journal',
            'peer review', 'reviewer', 'editorial',
            'publication', 'journal submission',
        ]
        
        # Generic Spam/Marketing
        spam_exclusions = [
            'unsubscribe', 'opt out', 'manage preferences',
            'update your settings', 'email preferences',
            'advertisement', 'sponsored', 'promoted',
        ]
        
        # Combine all exclusions
        all_exclusions = (
            linkedin_exclusions + job_alert_exclusions + 
            linkedin_marketing_exclusions + otp_exclusions + 
            survey_exclusions + promotion_exclusions +
            financial_exclusions + indeed_exclusions +
            academic_exclusions + spam_exclusions
        )
        
        # CHECK FOR EXCLUSIONS - If found, return 0 (reject)
        for exclusion in all_exclusions:
            if exclusion in subject or exclusion in body:
                # EXCEPTION: If it's a survey about application status, keep it
                if exclusion in survey_exclusions:
                    if 'application status' in subject or 'application status' in body:
                        break  # Don't exclude
                    if 'thank you for applying' in subject or 'application received' in subject:
                        break  # Don't exclude
                # Otherwise, exclude it
                return 0
        
        # CHECK SENDER EXCLUSIONS
        excluded_senders = [
            'match.indeed.com',
            'messages@linkedin.com',
            'jobalerts@linkedin.com',
            'news@linkedin.com',
            'marketing@',
            'newsletter@',
            'updates@',
        ]
        
        for excluded_sender in excluded_senders:
            if excluded_sender in from_email:
                return 0
        
        # ===== POSITIVE SCORING (Only if not excluded) =====
        
        # Automated reply indicators - EXPANDED
        automated_keywords = [
            'automatically', 'automated', 'auto-reply', 'do not reply',
            'this is an automated', 'this email was sent automatically',
            'please do not reply', 'no-reply', 'noreply',
            'automatic message', 'system generated', 'automatic notification',
            'unmonitored', 'this mailbox is not monitored',
        ]
        
        confirmation_keywords = [
            'received', 'confirmation', 'acknowledge', 'submitted',
            'thank you for applying', 'application received',
            'successfully submitted', 'received your application',
            'submission successful', 'confirmed', 'processing',
            'reviewing', 'under review', 'thank you for your interest',
            'application number', 'reference number', 'next steps',
            'what happens next', 'we will review', 'application status',
        ]
        
        job_keywords = [
            'position', 'role', 'job', 'career', 'opportunity',
            'employment', 'opening', 'vacancy', 'candidate',
            'applicant', 'hire', 'hiring', 'interview',
        ]
        
        # Check subject - LOWER THRESHOLD
        if any(keyword in subject for keyword in confirmation_keywords):
            score += 20
        
        if any(keyword in subject for keyword in job_keywords):
            score += 15
            
        if 'application' in subject:
            score += 10
        
        # Check from email - LOWER THRESHOLD
        if any(keyword in from_email for keyword in ['noreply', 'no-reply', 'automated', 'donotreply']):
            score += 20
        
        if any(keyword in from_email for keyword in ['careers', 'jobs', 'talent', 'recruitment', 'hr']):
            score += 15
        
        # Check body - LOWER THRESHOLD
        if any(keyword in body for keyword in automated_keywords):
            score += 15
        if any(keyword in body for keyword in confirmation_keywords):
            score += 10
        
        # Check for common ATS systems
        ats_systems = [
            'greenhouse', 'lever', 'workday', 'taleo', 'icims', 
            'successfactors', 'smartrecruiters', 'jobvite', 'bamboohr',
            'linkedin', 'indeed', 'ziprecruiter', 'ultipro',
            'workable', 'ashby', 'fountain', 'recruitee'
        ]
        if any(ats in from_email or ats in body for ats in ats_systems):
            score += 15
        
        # Additional boost for very common patterns
        if 'thank you for applying' in subject or 'thank you for applying' in body:
            score += 20
        
        if 'application received' in subject or 'application received' in body:
            score += 20
            
        return min(score, 100)
    
    def search_applications(self, days_back=90, min_confidence=30, num_date_windows=3):
        """Search for job application emails. Uses multiple date-range requests to cover older mail."""
        # 2 or 3 date windows to cover older mail (e.g. 0-90d, 90-180d, 180-270d)
        windows = [(days_back, None)]  # last N days
        if num_date_windows >= 2:
            windows.append((days_back * 2, days_back))   # N-2N days ago
        if num_date_windows >= 3:
            windows.append((days_back * 3, days_back * 2))  # 2N-3N days ago

        all_message_ids = set()
        messages = []

        try:
            for end_days, start_days in windows:
                query = self.build_search_query(days_back=end_days, older_than_days=start_days)
                if start_days is None:
                    label = f"last {end_days} days"
                else:
                    label = f"{start_days}-{end_days} days ago"
                print(f"\n🔍 Searching {label}...")
                print(f"Query: {query[:180]}...\n")

                page_token = None
                while True:
                    results = self.service.users().messages().list(
                        userId='me',
                        q=query,
                        maxResults=500,
                        pageToken=page_token
                    ).execute()
                    batch = results.get('messages', [])
                    for msg in batch:
                        if msg['id'] not in all_message_ids:
                            all_message_ids.add(msg['id'])
                            messages.append(msg)
                    page_token = results.get('nextPageToken')
                    if not page_token:
                        break

            if not messages:
                print("No job application emails found.")
                return []

            print(f"Found {len(messages)} potential matches. Analyzing...\n")

            for i, msg in enumerate(messages, 1):
                print(f"Processing {i}/{len(messages)}...", end='\r')
                details = self.get_message_details(msg['id'])

                if details:
                    confidence = self.is_automated_reply(details)
                    details['confidence_score'] = confidence

                    if confidence >= min_confidence:
                        self.applications.append(details)

            print(f"\n✓ Found {len(self.applications)} job applications (confidence >= {min_confidence}%)\n")
            return self.applications

        except Exception as e:
            print(f"Error searching emails: {e}")
            return []
    
    def generate_report(self, output_format='console', title='JOB APPLICATION TRACKER', file_base='job_applications'):
        """Generate a report of job applications"""
        if not self.applications:
            print("No applications to report.")
            return
        
        # Sort by date (most recent first)
        sorted_apps = sorted(self.applications, 
                           key=lambda x: x['date'], 
                           reverse=True)
        
        if output_format == 'console':
            print("=" * 80)
            print(f"{title} - SUMMARY")
            print("=" * 80)
            print(f"Total Applications Found: {len(sorted_apps)}\n")
            
            # Group by company
            by_company = defaultdict(list)
            for app in sorted_apps:
                by_company[app['company']].append(app)
            
            print(f"Companies Applied To: {len(by_company)}")
            print("-" * 80)
            
            for i, app in enumerate(sorted_apps, 1):
                print(f"\n{i}. {app['job_title']} at {app['company']}")
                print(f"   Date: {app['date']}")
                print(f"   From: {app['from']}")
                print(f"   Subject: {app['subject']}")
                print(f"   Confidence: {app['confidence_score']}%")
                print(f"   Preview: {app['snippet'][:100]}...")
            
            print("\n" + "=" * 80)
            print("\nCompany Breakdown:")
            print("-" * 80)
            for company, apps in sorted(by_company.items(), key=lambda x: len(x[1]), reverse=True):
                print(f"{company}: {len(apps)} application(s)")
        
        elif output_format == 'json':
            with open(f'{file_base}.json', 'w') as f:
                json.dump(sorted_apps, f, indent=2)
            print(f"✓ Saved report to {file_base}.json")
        
        elif output_format == 'csv':
            import csv
            with open(f'{file_base}.csv', 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=['date', 'company', 'job_title', 'from', 'subject', 'confidence_score'])
                writer.writeheader()
                for app in sorted_apps:
                    writer.writerow({
                        'date': app['date'],
                        'company': app['company'],
                        'job_title': app['job_title'],
                        'from': app['from'],
                        'subject': app['subject'],
                        'confidence_score': app['confidence_score']
                    })
            print(f"✓ Saved report to {file_base}.csv")


def main():
    """Main function to run the tracker"""
    tracker = JobApplicationTracker()
    
    # Authenticate
    tracker.authenticate()
    
    # Search for applications (last 90 days, minimum 50% confidence, 3 date windows)
    applications = tracker.search_applications(days_back=90, min_confidence=50, num_date_windows=3)
    
    # Generate report
    tracker.generate_report(output_format='console')
    
    # Also save as JSON and CSV
    if applications:
        tracker.generate_report(output_format='json')
        tracker.generate_report(output_format='csv')
        print("\n✓ Reports saved to job_applications.json and job_applications.csv")


if __name__ == "__main__":
    main()
