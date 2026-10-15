enum UserRole {
  superAdmin('SUPER_ADMIN'),
  addaManager('ADDA_MANAGER'),
  contractor('CONTRACTOR'),
  dumperOwner('DUMPER_OWNER');

  const UserRole(this.value);
  final String value;

  static UserRole fromString(String v) => UserRole.values.firstWhere(
        (e) => e.value == v,
        orElse: () => UserRole.addaManager,
      );

  String get label {
    switch (this) {
      case UserRole.superAdmin:
        return 'Super Admin';
      case UserRole.addaManager:
        return 'Adda Manager';
      case UserRole.contractor:
        return 'Contractor';
      case UserRole.dumperOwner:
        return 'Dumper Owner';
    }
  }
}

enum TripStatus {
  draft('DRAFT'),
  assigned('ASSIGNED'),
  builtyIssued('BUILTY_ISSUED'),
  loading('LOADING'),
  loaded('LOADED'),
  onRoute('ON_ROUTE'),
  reached('REACHED'),
  measurementVerified('MEASUREMENT_VERIFIED'),
  paymentPending('PAYMENT_PENDING'),
  paid('PAID'),
  completed('COMPLETED'),
  cancelled('CANCELLED');

  const TripStatus(this.value);
  final String value;

  static TripStatus? fromString(String? v) {
    if (v == null) return null;
    for (final s in TripStatus.values) {
      if (s.value == v) return s;
    }
    return null;
  }

  String get label => value.replaceAll('_', ' ');
}

enum PaymentStatus {
  pending('PENDING'),
  partial('PARTIAL'),
  paid('PAID');

  const PaymentStatus(this.value);
  final String value;

  static PaymentStatus? fromString(String? v) {
    if (v == null) return null;
    for (final s in PaymentStatus.values) {
      if (s.value == v) return s;
    }
    return null;
  }
}

enum RoyaltyStatus {
  pending('PENDING'),
  paid('PAID'),
  notApplicable('NOT_APPLICABLE');

  const RoyaltyStatus(this.value);
  final String value;
}

enum ReportType {
  dailyTrips('daily-trips', 'Daily Trips'),
  monthlyTrips('monthly-trips', 'Monthly Trips'),
  contractor('contractor', 'Contractor Report'),
  adda('adda', 'Adda Report'),
  dumperOwnerStatement('dumper-owner-statement', 'Dumper Owner Statement'),
  dumperPerformance('dumper-performance', 'Dumper Performance'),
  royalty('royalty', 'Royalty Report'),
  fuel('fuel', 'Fuel Report'),
  commission('commission', 'Commission Report'),
  payment('payment', 'Payment Report'),
  outstandingPayments('outstanding-payments', 'Outstanding Payments'),
  materialWise('material-wise', 'Material-wise'),
  projectWise('project-wise', 'Project-wise'),
  completeFinancial('complete-financial', 'Complete Financial');

  const ReportType(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static List<ReportType> get all => ReportType.values;
}
