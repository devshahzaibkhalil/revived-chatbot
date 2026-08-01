"""V9.9 data upgrade: import the Window Cleaning Services FAQ entries."""
from seed_faq import run as seed_faqs


if __name__ == "__main__":
    seed_faqs()
    print("V9.9 window cleaning FAQ upgrade complete.")
