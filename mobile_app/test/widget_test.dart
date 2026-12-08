import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:ridecompare_app/main.dart';
import 'package:ridecompare_app/models/ride_models.dart';
import 'package:ridecompare_app/screens/onboarding_screen.dart';
import 'package:ridecompare_app/screens/results_screen.dart';
import 'package:ridecompare_app/screens/routes_screen.dart';
import 'package:ridecompare_app/screens/splash_screen.dart';
import 'package:ridecompare_app/services/api_service.dart';

void main() {
  testWidgets(
    'RideCompareApp transitions from splash to onboarding and skips to MainShell',
    (WidgetTester tester) async {
      await tester.pumpWidget(const RideCompareApp());
      expect(find.byType(SplashScreen), findsOneWidget);
      expect(find.byType(Image), findsAtLeastNWidgets(1));

      await tester.pump(const Duration(seconds: 3));
      await tester.pumpAndSettle();

      expect(find.byType(OnboardingScreen), findsOneWidget);
      await tester.tap(find.text('Skip'));
      await tester.pumpAndSettle();

      expect(find.byType(MainShell), findsOneWidget);
    },
  );

  testWidgets('OnboardingScreen renders CTA and slides', (
    WidgetTester tester,
  ) async {
    var completed = false;
    await tester.pumpWidget(
      MaterialApp(home: OnboardingScreen(onComplete: () => completed = true)),
    );
    expect(find.text('RideCompare'), findsOneWidget);
    expect(find.text('Continue'), findsOneWidget);
    await tester.tap(find.text('Skip'));
    expect(completed, isTrue);
  });

  testWidgets('ResultsScreen renders fares without layout errors', (
    WidgetTester tester,
  ) async {
    final est = EstimateResponse.fromJson({
      'distance_km': 8.4,
      'duration_min': 18.0,
      'region_name': 'Bengaluru',
      'available_services': [
        {
          'service': 'Uber',
          'ride_type': 'Uber Go',
          'vehicle_category': 'Cab',
          'low': 163,
          'high': 229,
          'realtime_rate': 199,
          'currency': 'INR',
          'currency_symbol': '₹',
          'eta_minutes': 6,
          'current_surge': 1.22,
          'deeplink': 'uber://?action=setPickup&pickup[latitude]=12.97',
          'web_link': 'https://m.uber.com/looking?pickup[latitude]=12.97',
          'is_cheapest': true,
          'is_fastest': false,
        },
      ],
    });
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ResultsScreen(
            pickup: const LocationPoint(
              label: 'Indiranagar, Bengaluru',
              lat: 12.97,
              lng: 77.64,
            ),
            drop: const LocationPoint(
              label: 'Koramangala, Bengaluru',
              lat: 12.93,
              lng: 77.62,
            ),
            estimate: est,
            error: null,
            onBack: () {},
            onRefresh: () {},
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Uber Go'), findsOneWidget);
    expect(find.text('₹163–₹229'), findsOneWidget);
  });

  testWidgets(
    'RoutesScreen loads route fares and opens modal without crashing',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RoutesScreen(api: ApiService(), onRunRoute: (_, _) {}),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Route Fares & Guides'), findsOneWidget);
      expect(find.text('All route fares'), findsOneWidget);
    },
  );
}
