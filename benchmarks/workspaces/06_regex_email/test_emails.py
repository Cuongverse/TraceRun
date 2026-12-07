from emails import extract_emails


def test_standard_and_complex_emails():
    text = "Contact alice.smith+work@sub.example.co.uk or bob_99@company.io."
    assert extract_emails(text) == [
        "alice.smith+work@sub.example.co.uk",
        "bob_99@company.io",
    ]
