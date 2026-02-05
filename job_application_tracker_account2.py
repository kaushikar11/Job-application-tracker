"""
Job Application Tracker - Second account (credentials1.json)
Same logic as job_application_tracker.py: job applications only (no NYU-specific opportunities).
Saves to separate files: job_applications_account2.json and job_applications_account2.csv

Run from the same directory as job_application_tracker.py.
Requirements: pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib
"""

from job_application_tracker import JobApplicationTracker


def main():
    """Run job application tracker for account 2 (credentials1.json). Saves to job_applications_account2.*"""
    tracker = JobApplicationTracker()
    tracker.authenticate(credentials_file='credentials1.json', token_file='token1.pickle')

    applications = tracker.search_applications(days_back=90, min_confidence=50, num_date_windows=3)
    tracker.generate_report(
        output_format='console',
        title='JOB APPLICATION TRACKER (Account 2)'
    )
    if applications:
        tracker.generate_report(output_format='json', file_base='job_applications_account2')
        tracker.generate_report(output_format='csv', file_base='job_applications_account2')
        print("\n✓ Job reports saved to job_applications_account2.json and job_applications_account2.csv")


if __name__ == "__main__":
    main()
