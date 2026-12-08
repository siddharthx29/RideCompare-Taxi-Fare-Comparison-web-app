from datetime import datetime

def calculate_fare(distance, base_price=2.0, price_per_mile=1.5):
    """Calculate taxi fare based on distance."""
    return base_price + (distance * price_per_mile)

def main():
    print(f"Taxi Fare Calculator - {datetime.now()}")
    # Test calculation
    fare = calculate_fare(10.0)
    print(f"Sample fare for 10 miles: ${fare:.2f}")

if __name__ == "__main__":
    main()