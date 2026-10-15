import 'package:hdmc_mobile/core/constants/enums.dart';

class PaginatedResponse<T> {
  PaginatedResponse({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
  });

  final List<T> items;
  final int total;
  final int page;
  final int pageSize;

  factory PaginatedResponse.fromJson(
    Map<String, dynamic> json,
    T Function(Map<String, dynamic>) fromJsonT,
  ) {
    final rawItems = json['items'] as List<dynamic>? ?? [];
    return PaginatedResponse(
      items: rawItems.map((e) => fromJsonT(e as Map<String, dynamic>)).toList(),
      total: json['total'] as int? ?? rawItems.length,
      page: json['page'] as int? ?? 1,
      pageSize: json['page_size'] as int? ?? rawItems.length,
    );
  }
}

typedef ListParams = Map<String, dynamic>;

class User {
  User({
    required this.id,
    required this.email,
    required this.fullName,
    required this.role,
    required this.isActive,
    this.phone,
  });

  final String id;
  final String email;
  final String fullName;
  final UserRole role;
  final bool isActive;
  final String? phone;

  factory User.fromJson(Map<String, dynamic> json) => User(
        id: json['id'].toString(),
        email: json['email'] as String,
        fullName: json['full_name'] as String,
        phone: json['phone'] as String?,
        role: UserRole.fromString(json['role'] as String),
        isActive: json['is_active'] as bool? ?? true,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'email': email,
        'full_name': fullName,
        'phone': phone,
        'role': role.value,
        'is_active': isActive,
      };
}

class DashboardStats {
  DashboardStats({
    this.totalContractors = 0,
    this.totalAddas = 0,
    this.totalDumperOwners = 0,
    this.totalDumpers = 0,
    this.totalDrivers = 0,
    this.totalContracts = 0,
    this.totalTrips = 0,
    this.tripsToday = 0,
    this.activeTrips = 0,
    this.completedTrips = 0,
    this.pendingTrips = 0,
    this.cancelledTrips = 0,
    this.paymentPendingTrips = 0,
    this.totalGrossFare = 0,
    this.totalCommission = 0,
    this.totalFuel = 0,
    this.totalRoyalty = 0,
    this.totalNetPayments = 0,
    this.pendingPaymentsAmount = 0,
    this.paidAmount = 0,
  });

  final int totalContractors;
  final int totalAddas;
  final int totalDumperOwners;
  final int totalDumpers;
  final int totalDrivers;
  final int totalContracts;
  final int totalTrips;
  final int tripsToday;
  final int activeTrips;
  final int completedTrips;
  final int pendingTrips;
  final int cancelledTrips;
  final int paymentPendingTrips;
  final double totalGrossFare;
  final double totalCommission;
  final double totalFuel;
  final double totalRoyalty;
  final double totalNetPayments;
  final double pendingPaymentsAmount;
  final double paidAmount;

  factory DashboardStats.fromJson(Map<String, dynamic> json) => DashboardStats(
        totalContractors: json['total_contractors'] as int? ?? 0,
        totalAddas: json['total_addas'] as int? ?? 0,
        totalDumperOwners: json['total_dumper_owners'] as int? ?? 0,
        totalDumpers: json['total_dumpers'] as int? ?? 0,
        totalDrivers: json['total_drivers'] as int? ?? 0,
        totalContracts: json['total_contracts'] as int? ?? 0,
        totalTrips: json['total_trips'] as int? ?? 0,
        tripsToday: json['trips_today'] as int? ?? 0,
        activeTrips: json['active_trips'] as int? ?? 0,
        completedTrips: json['completed_trips'] as int? ?? 0,
        pendingTrips: json['pending_trips'] as int? ?? 0,
        cancelledTrips: json['cancelled_trips'] as int? ?? 0,
        paymentPendingTrips: json['payment_pending_trips'] as int? ?? 0,
        totalGrossFare: (json['total_gross_fare'] as num?)?.toDouble() ?? 0,
        totalCommission: (json['total_commission'] as num?)?.toDouble() ?? 0,
        totalFuel: (json['total_fuel'] as num?)?.toDouble() ?? 0,
        totalRoyalty: (json['total_royalty'] as num?)?.toDouble() ?? 0,
        totalNetPayments: (json['total_net_payments'] as num?)?.toDouble() ?? 0,
        pendingPaymentsAmount: (json['pending_payments_amount'] as num?)?.toDouble() ?? 0,
        paidAmount: (json['paid_amount'] as num?)?.toDouble() ?? 0,
      );
}

class RecentTripItem {
  RecentTripItem({
    required this.id,
    required this.tripNumber,
    required this.tripDate,
    required this.tripStatus,
    this.builtyNumber,
    this.vehicleNumber,
    this.materialName,
    this.loadingPoint,
    this.destination,
    this.grossFare,
    this.netDumperPayment,
  });

  final String id;
  final String tripNumber;
  final String? builtyNumber;
  final String tripDate;
  final String? vehicleNumber;
  final String? materialName;
  final String? loadingPoint;
  final String? destination;
  final String tripStatus;
  final double? grossFare;
  final double? netDumperPayment;

  factory RecentTripItem.fromJson(Map<String, dynamic> json) => RecentTripItem(
        id: json['id'].toString(),
        tripNumber: json['trip_number'] as String,
        builtyNumber: json['builty_number'] as String?,
        tripDate: json['trip_date'] as String,
        vehicleNumber: json['vehicle_number'] as String?,
        materialName: json['material_name'] as String?,
        loadingPoint: json['loading_point'] as String?,
        destination: json['destination'] as String?,
        tripStatus: json['trip_status'] as String,
        grossFare: (json['gross_fare'] as num?)?.toDouble(),
        netDumperPayment: (json['net_dumper_payment'] as num?)?.toDouble(),
      );
}

class DashboardData {
  DashboardData({required this.stats, required this.recentTrips});

  final DashboardStats stats;
  final List<RecentTripItem> recentTrips;

  factory DashboardData.fromJson(Map<String, dynamic> json) => DashboardData(
        stats: DashboardStats.fromJson(json['stats'] as Map<String, dynamic>),
        recentTrips: (json['recent_trips'] as List<dynamic>? ?? [])
            .map((e) => RecentTripItem.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class Trip {
  Trip({
    required this.id,
    required this.tripNumber,
    required this.tripDate,
    required this.tripStatus,
    required this.royaltyStatus,
    required this.reachingStatus,
    required this.paymentStatus,
    this.builtyNumber,
    this.contractorId,
    this.contractId,
    this.addaId,
    this.addaManagerId,
    this.dumperOwnerId,
    this.dumperId,
    this.driverId,
    this.materialId,
    this.supplierId,
    this.loadingPoint,
    this.destination,
    this.grossWeightKg,
    this.tareWeightKg,
    this.netWeightKg,
    this.netTons,
    this.grossFare,
    this.royaltyAmount,
    this.royaltyPaidBy,
    this.fuelAmount,
    this.commissionAmount,
    this.netDumperPayment,
    this.notes,
    this.contractorName,
    this.addaName,
    this.dumperOwnerName,
    this.vehicleNumber,
    this.driverName,
    this.materialName,
    this.supplierName,
  });

  final String id;
  final String tripNumber;
  final String? builtyNumber;
  final String tripDate;
  final String? contractorId;
  final String? contractId;
  final String? addaId;
  final String? addaManagerId;
  final String? dumperOwnerId;
  final String? dumperId;
  final String? driverId;
  final String? materialId;
  final String? supplierId;
  final String? loadingPoint;
  final String? destination;
  final double? grossWeightKg;
  final double? tareWeightKg;
  final double? netWeightKg;
  final double? netTons;
  final double? grossFare;
  final double? royaltyAmount;
  final String? royaltyPaidBy;
  final String royaltyStatus;
  final double? fuelAmount;
  final double? commissionAmount;
  final double? netDumperPayment;
  final String reachingStatus;
  final String paymentStatus;
  final String tripStatus;
  final String? notes;
  final String? contractorName;
  final String? addaName;
  final String? dumperOwnerName;
  final String? vehicleNumber;
  final String? driverName;
  final String? materialName;
  final String? supplierName;

  factory Trip.fromJson(Map<String, dynamic> json) => Trip(
        id: json['id'].toString(),
        tripNumber: json['trip_number'] as String,
        builtyNumber: json['builty_number'] as String?,
        tripDate: json['trip_date'] as String,
        contractorId: json['contractor_id']?.toString(),
        contractId: json['contract_id']?.toString(),
        addaId: json['adda_id']?.toString(),
        addaManagerId: json['adda_manager_id']?.toString(),
        dumperOwnerId: json['dumper_owner_id']?.toString(),
        dumperId: json['dumper_id']?.toString(),
        driverId: json['driver_id']?.toString(),
        materialId: json['material_id']?.toString(),
        supplierId: json['supplier_id']?.toString(),
        loadingPoint: json['loading_point'] as String?,
        destination: json['destination'] as String?,
        grossWeightKg: (json['gross_weight_kg'] as num?)?.toDouble(),
        tareWeightKg: (json['tare_weight_kg'] as num?)?.toDouble(),
        netWeightKg: (json['net_weight_kg'] as num?)?.toDouble(),
        netTons: (json['net_tons'] as num?)?.toDouble(),
        grossFare: (json['gross_fare'] as num?)?.toDouble(),
        royaltyAmount: (json['royalty_amount'] as num?)?.toDouble(),
        royaltyPaidBy: json['royalty_paid_by'] as String?,
        royaltyStatus: json['royalty_status'] as String? ?? 'PENDING',
        fuelAmount: (json['fuel_amount'] as num?)?.toDouble(),
        commissionAmount: (json['commission_amount'] as num?)?.toDouble(),
        netDumperPayment: (json['net_dumper_payment'] as num?)?.toDouble(),
        reachingStatus: json['reaching_status'] as String? ?? 'PENDING',
        paymentStatus: json['payment_status'] as String? ?? 'PENDING',
        tripStatus: json['trip_status'] as String,
        notes: json['notes'] as String?,
        contractorName: json['contractor_name'] as String?,
        addaName: json['adda_name'] as String?,
        dumperOwnerName: json['dumper_owner_name'] as String?,
        vehicleNumber: json['vehicle_number'] as String?,
        driverName: json['driver_name'] as String?,
        materialName: json['material_name'] as String?,
        supplierName: json['supplier_name'] as String?,
      );

  Map<String, dynamic> toCreateJson() => {
        'trip_date': tripDate,
        if (builtyNumber != null) 'builty_number': builtyNumber,
        if (contractorId != null) 'contractor_id': contractorId,
        if (contractId != null) 'contract_id': contractId,
        if (addaId != null) 'adda_id': addaId,
        if (addaManagerId != null) 'adda_manager_id': addaManagerId,
        if (dumperOwnerId != null) 'dumper_owner_id': dumperOwnerId,
        if (dumperId != null) 'dumper_id': dumperId,
        if (driverId != null) 'driver_id': driverId,
        if (materialId != null) 'material_id': materialId,
        if (supplierId != null) 'supplier_id': supplierId,
        if (loadingPoint != null) 'loading_point': loadingPoint,
        if (destination != null) 'destination': destination,
        if (grossFare != null) 'gross_fare': grossFare,
        if (notes != null) 'notes': notes,
      };
}

class Measurement {
  Measurement({
    required this.id,
    required this.tripId,
    this.grossWeightKg,
    this.tareWeightKg,
    this.netWeightKg,
    this.netTons,
    this.verificationStatus,
    this.notes,
    this.builtyNumber,
    this.vehicleNumber,
  });

  final String id;
  final String tripId;
  final double? grossWeightKg;
  final double? tareWeightKg;
  final double? netWeightKg;
  final double? netTons;
  final String? verificationStatus;
  final String? notes;
  final String? builtyNumber;
  final String? vehicleNumber;

  factory Measurement.fromJson(Map<String, dynamic> json) => Measurement(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        grossWeightKg: (json['gross_weight_kg'] as num?)?.toDouble(),
        tareWeightKg: (json['tare_weight_kg'] as num?)?.toDouble(),
        netWeightKg: (json['net_weight_kg'] as num?)?.toDouble(),
        netTons: (json['net_tons'] as num?)?.toDouble(),
        verificationStatus: json['verification_status'] as String?,
        notes: json['notes'] as String?,
        builtyNumber: json['builty_number'] as String?,
        vehicleNumber: json['vehicle_number'] as String?,
      );
}

class RoyaltyRecord {
  RoyaltyRecord({
    required this.id,
    required this.tripId,
    required this.status,
    this.amount,
    this.paidBy,
    this.receiptNumber,
    this.notes,
  });

  final String id;
  final String tripId;
  final double? amount;
  final String? paidBy;
  final String status;
  final String? receiptNumber;
  final String? notes;

  factory RoyaltyRecord.fromJson(Map<String, dynamic> json) => RoyaltyRecord(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        amount: (json['amount'] as num?)?.toDouble(),
        paidBy: json['paid_by'] as String?,
        status: json['status'] as String? ?? 'PENDING',
        receiptNumber: json['receipt_number'] as String?,
        notes: json['notes'] as String?,
      );
}

class FuelRecord {
  FuelRecord({
    required this.id,
    required this.tripId,
    this.amount,
    this.liters,
    this.station,
    this.receiptNumber,
    this.notes,
  });

  final String id;
  final String tripId;
  final double? amount;
  final double? liters;
  final String? station;
  final String? receiptNumber;
  final String? notes;

  factory FuelRecord.fromJson(Map<String, dynamic> json) => FuelRecord(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        amount: (json['amount'] as num?)?.toDouble() ??
            (json['fuel_amount'] as num?)?.toDouble(),
        liters: (json['liters'] as num?)?.toDouble() ??
            (json['fuel_liters'] as num?)?.toDouble(),
        station: json['station'] as String?,
        receiptNumber: json['receipt_number'] as String?,
        notes: json['notes'] as String?,
      );
}

class CommissionRecord {
  CommissionRecord({
    required this.id,
    required this.tripId,
    this.amount,
    this.commissionType,
    this.notes,
  });

  final String id;
  final String tripId;
  final double? amount;
  final String? commissionType;
  final String? notes;

  factory CommissionRecord.fromJson(Map<String, dynamic> json) => CommissionRecord(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        amount: (json['amount'] as num?)?.toDouble() ??
            (json['commission_amount'] as num?)?.toDouble(),
        commissionType: json['commission_type'] as String?,
        notes: json['notes'] as String?,
      );
}

class ReachingRecord {
  ReachingRecord({
    required this.id,
    required this.tripId,
    required this.status,
    this.reachedAt,
    this.verifiedAt,
    this.notes,
  });

  final String id;
  final String tripId;
  final String status;
  final String? reachedAt;
  final String? verifiedAt;
  final String? notes;

  factory ReachingRecord.fromJson(Map<String, dynamic> json) => ReachingRecord(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        status: json['status'] as String,
        reachedAt: json['reached_at'] as String?,
        verifiedAt: json['verified_at'] as String?,
        notes: json['notes'] as String?,
      );
}

class Payment {
  Payment({
    required this.id,
    required this.tripId,
    required this.status,
    this.tripNumber,
    this.partyName,
    this.partyType,
    this.partyId,
    this.grossAmount,
    this.deductions,
    this.netAmount,
    this.paidAmount,
    this.remainingAmount,
    this.paymentDate,
    this.paymentMethod,
    this.referenceNumber,
    this.notes,
  });

  final String id;
  final String tripId;
  final String? tripNumber;
  final String? partyName;
  final String? partyType;
  final String? partyId;
  final double? grossAmount;
  final double? deductions;
  final double? netAmount;
  final double? paidAmount;
  final double? remainingAmount;
  final String? paymentDate;
  final String? paymentMethod;
  final String? referenceNumber;
  final String status;
  final String? notes;

  factory Payment.fromJson(Map<String, dynamic> json) => Payment(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        tripNumber: json['trip_number'] as String?,
        partyName: json['party_name'] as String?,
        partyType: json['party_type'] as String?,
        partyId: json['party_id']?.toString(),
        grossAmount: (json['gross_amount'] as num?)?.toDouble(),
        deductions: (json['deductions'] as num?)?.toDouble(),
        netAmount: (json['net_amount'] as num?)?.toDouble(),
        paidAmount: (json['paid_amount'] as num?)?.toDouble(),
        remainingAmount: (json['remaining_amount'] as num?)?.toDouble(),
        paymentDate: json['payment_date'] as String?,
        paymentMethod: json['payment_method'] as String?,
        referenceNumber: json['reference_number'] as String?,
        status: json['status'] as String? ?? 'PENDING',
        notes: json['notes'] as String?,
      );

  Map<String, dynamic> toCreateJson() => {
        'trip_id': tripId,
        'gross_amount': grossAmount ?? 0,
        'deductions': deductions ?? 0,
        'net_amount': netAmount ?? 0,
        'paid_amount': paidAmount ?? 0,
        'remaining_amount': remainingAmount ?? 0,
        if (partyName != null) 'party_name': partyName,
        if (partyType != null) 'party_type': partyType,
        if (partyId != null) 'party_id': partyId,
        if (paymentDate != null) 'payment_date': paymentDate,
        if (paymentMethod != null) 'payment_method': paymentMethod,
        if (referenceNumber != null) 'reference_number': referenceNumber,
        if (notes != null) 'notes': notes,
        'status': status,
      };
}

class TripDocument {
  TripDocument({
    required this.id,
    required this.tripId,
    required this.documentType,
    this.fileName,
    this.downloadUrl,
    this.uploadedAt,
  });

  final String id;
  final String tripId;
  final String documentType;
  final String? fileName;
  final String? downloadUrl;
  final String? uploadedAt;

  factory TripDocument.fromJson(Map<String, dynamic> json) => TripDocument(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        documentType: json['document_type'] as String,
        fileName: json['file_name'] as String?,
        downloadUrl: json['download_url'] as String?,
        uploadedAt: json['uploaded_at'] as String?,
      );
}

class BuiltyRecord {
  BuiltyRecord({
    required this.id,
    required this.tripId,
    this.builtyNumber,
    this.issuedAt,
    this.notes,
  });

  final String id;
  final String tripId;
  final String? builtyNumber;
  final String? issuedAt;
  final String? notes;

  factory BuiltyRecord.fromJson(Map<String, dynamic> json) => BuiltyRecord(
        id: json['id'].toString(),
        tripId: json['trip_id']?.toString() ?? '',
        builtyNumber: json['builty_number'] as String?,
        issuedAt: json['issued_at'] as String?,
        notes: json['notes'] as String?,
      );
}

class AuditLogEntry {
  AuditLogEntry({
    required this.id,
    required this.action,
    required this.entityType,
    required this.entityId,
    required this.createdAt,
    this.userId,
    this.userName,
    this.oldValue,
    this.newValue,
  });

  final String id;
  final String? userId;
  final String? userName;
  final String action;
  final String entityType;
  final String entityId;
  final String? oldValue;
  final String? newValue;
  final String createdAt;

  factory AuditLogEntry.fromJson(Map<String, dynamic> json) => AuditLogEntry(
        id: json['id'].toString(),
        userId: json['user_id']?.toString(),
        userName: json['user_name'] as String?,
        action: json['action'] as String,
        entityType: json['entity_type'] as String,
        entityId: json['entity_id'].toString(),
        oldValue: json['old_value'] as String?,
        newValue: json['new_value'] as String?,
        createdAt: json['created_at'] as String,
      );
}

class TripAggregate extends Trip {
  TripAggregate({
    required super.id,
    required super.tripNumber,
    required super.tripDate,
    required super.tripStatus,
    required super.royaltyStatus,
    required super.reachingStatus,
    required super.paymentStatus,
    super.builtyNumber,
    super.contractorId,
    super.contractId,
    super.addaId,
    super.addaManagerId,
    super.dumperOwnerId,
    super.dumperId,
    super.driverId,
    super.materialId,
    super.supplierId,
    super.loadingPoint,
    super.destination,
    super.grossWeightKg,
    super.tareWeightKg,
    super.netWeightKg,
    super.netTons,
    super.grossFare,
    super.royaltyAmount,
    super.royaltyPaidBy,
    super.fuelAmount,
    super.commissionAmount,
    super.netDumperPayment,
    super.notes,
    super.contractorName,
    super.addaName,
    super.dumperOwnerName,
    super.vehicleNumber,
    super.driverName,
    super.materialName,
    super.supplierName,
    this.measurements = const [],
    this.royalties = const [],
    this.fuelRecords = const [],
    this.commissions = const [],
    this.reachings = const [],
    this.payments = const [],
    this.documents = const [],
    this.builty,
    this.auditTrail = const [],
  });

  final List<Measurement> measurements;
  final List<RoyaltyRecord> royalties;
  final List<FuelRecord> fuelRecords;
  final List<CommissionRecord> commissions;
  final List<ReachingRecord> reachings;
  final List<Payment> payments;
  final List<TripDocument> documents;
  final BuiltyRecord? builty;
  final List<AuditLogEntry> auditTrail;

  factory TripAggregate.fromJson(Map<String, dynamic> json) {
    final base = Trip.fromJson(json);
    return TripAggregate(
      id: base.id,
      tripNumber: base.tripNumber,
      tripDate: base.tripDate,
      tripStatus: base.tripStatus,
      royaltyStatus: base.royaltyStatus,
      reachingStatus: base.reachingStatus,
      paymentStatus: base.paymentStatus,
      builtyNumber: base.builtyNumber,
      contractorId: base.contractorId,
      contractId: base.contractId,
      addaId: base.addaId,
      addaManagerId: base.addaManagerId,
      dumperOwnerId: base.dumperOwnerId,
      dumperId: base.dumperId,
      driverId: base.driverId,
      materialId: base.materialId,
      supplierId: base.supplierId,
      loadingPoint: base.loadingPoint,
      destination: base.destination,
      grossWeightKg: base.grossWeightKg,
      tareWeightKg: base.tareWeightKg,
      netWeightKg: base.netWeightKg,
      netTons: base.netTons,
      grossFare: base.grossFare,
      royaltyAmount: base.royaltyAmount,
      royaltyPaidBy: base.royaltyPaidBy,
      fuelAmount: base.fuelAmount,
      commissionAmount: base.commissionAmount,
      netDumperPayment: base.netDumperPayment,
      notes: base.notes,
      contractorName: base.contractorName,
      addaName: base.addaName,
      dumperOwnerName: base.dumperOwnerName,
      vehicleNumber: base.vehicleNumber,
      driverName: base.driverName,
      materialName: base.materialName,
      supplierName: base.supplierName,
      measurements: (json['measurements'] as List<dynamic>? ?? [])
          .map((e) => Measurement.fromJson(e as Map<String, dynamic>))
          .toList(),
      royalties: (json['royalties'] as List<dynamic>? ?? [])
          .map((e) => RoyaltyRecord.fromJson(e as Map<String, dynamic>))
          .toList(),
      fuelRecords: (json['fuel_records'] as List<dynamic>? ?? [])
          .map((e) => FuelRecord.fromJson(e as Map<String, dynamic>))
          .toList(),
      commissions: (json['commissions'] as List<dynamic>? ?? [])
          .map((e) => CommissionRecord.fromJson(e as Map<String, dynamic>))
          .toList(),
      reachings: (json['reachings'] as List<dynamic>? ?? [])
          .map((e) => ReachingRecord.fromJson(e as Map<String, dynamic>))
          .toList(),
      payments: (json['payments'] as List<dynamic>? ?? [])
          .map((e) => Payment.fromJson(e as Map<String, dynamic>))
          .toList(),
      documents: (json['documents'] as List<dynamic>? ?? [])
          .map((e) => TripDocument.fromJson(e as Map<String, dynamic>))
          .toList(),
      builty: json['builty'] != null
          ? BuiltyRecord.fromJson(json['builty'] as Map<String, dynamic>)
          : null,
      auditTrail: (json['audit_trail'] as List<dynamic>? ?? [])
          .map((e) => AuditLogEntry.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class Contractor {
  Contractor({
    required this.id,
    required this.name,
    required this.status,
    this.companyName,
    this.contactPerson,
    this.phone,
    this.email,
    this.address,
    this.ntn,
    this.notes,
    this.userId,
  });

  final String id;
  final String name;
  final String? companyName;
  final String? contactPerson;
  final String? phone;
  final String? email;
  final String? address;
  final String? ntn;
  final String status;
  final String? notes;
  final String? userId;

  factory Contractor.fromJson(Map<String, dynamic> json) => Contractor(
        id: json['id'].toString(),
        name: json['name'] as String,
        companyName: json['company_name'] as String?,
        contactPerson: json['contact_person'] as String?,
        phone: json['phone'] as String?,
        email: json['email'] as String?,
        address: json['address'] as String?,
        ntn: json['ntn'] as String?,
        status: json['status'] as String? ?? 'ACTIVE',
        notes: json['notes'] as String?,
        userId: json['user_id']?.toString(),
      );
}

class Adda {
  Adda({
    required this.id,
    required this.name,
    required this.status,
    this.location,
    this.contactPerson,
    this.phone,
    this.email,
    this.notes,
  });

  final String id;
  final String name;
  final String? location;
  final String? contactPerson;
  final String? phone;
  final String? email;
  final String status;
  final String? notes;

  factory Adda.fromJson(Map<String, dynamic> json) => Adda(
        id: json['id'].toString(),
        name: json['name'] as String,
        location: json['location'] as String?,
        contactPerson: json['contact_person'] as String?,
        phone: json['phone'] as String?,
        email: json['email'] as String?,
        status: json['status'] as String? ?? 'ACTIVE',
        notes: json['notes'] as String?,
      );
}

class DumperOwner {
  DumperOwner({
    required this.id,
    required this.name,
    required this.status,
    this.contactPerson,
    this.phone,
    this.email,
    this.address,
    this.cnic,
    this.notes,
    this.userId,
  });

  final String id;
  final String name;
  final String? contactPerson;
  final String? phone;
  final String? email;
  final String? address;
  final String? cnic;
  final String status;
  final String? notes;
  final String? userId;

  factory DumperOwner.fromJson(Map<String, dynamic> json) => DumperOwner(
        id: json['id'].toString(),
        name: json['name'] as String,
        contactPerson: json['contact_person'] as String?,
        phone: json['phone'] as String?,
        email: json['email'] as String?,
        address: json['address'] as String?,
        cnic: json['cnic'] as String?,
        status: json['status'] as String? ?? 'ACTIVE',
        notes: json['notes'] as String?,
        userId: json['user_id']?.toString(),
      );
}

class Dumper {
  Dumper({
    required this.id,
    required this.vehicleNumber,
    required this.ownerId,
    required this.status,
    required this.isActive,
    this.driverId,
    this.addaId,
    this.capacityTons,
    this.vehicleType,
    this.model,
    this.registrationNumber,
    this.registrationExpiry,
    this.currentLocation,
    this.notes,
    this.ownerName,
  });

  final String id;
  final String vehicleNumber;
  final String ownerId;
  final String? driverId;
  final String? addaId;
  final double? capacityTons;
  final String? vehicleType;
  final String? model;
  final String? registrationNumber;
  final String? registrationExpiry;
  final String status;
  final String? currentLocation;
  final bool isActive;
  final String? notes;
  final String? ownerName;

  factory Dumper.fromJson(Map<String, dynamic> json) => Dumper(
        id: json['id'].toString(),
        vehicleNumber: json['vehicle_number'] as String,
        ownerId: json['owner_id'].toString(),
        driverId: json['driver_id']?.toString(),
        addaId: json['adda_id']?.toString(),
        capacityTons: (json['capacity_tons'] as num?)?.toDouble(),
        vehicleType: json['vehicle_type'] as String?,
        model: json['model'] as String?,
        registrationNumber: json['registration_number'] as String?,
        registrationExpiry: json['registration_expiry'] as String?,
        status: json['status'] as String? ?? 'AVAILABLE',
        currentLocation: json['current_location'] as String?,
        isActive: json['is_active'] as bool? ?? true,
        notes: json['notes'] as String?,
        ownerName: json['owner_name'] as String?,
      );
}

class Driver {
  Driver({
    required this.id,
    required this.ownerId,
    required this.name,
    required this.status,
    required this.isActive,
    this.phone,
    this.cnic,
    this.licenseNumber,
    this.licenseExpiry,
    this.notes,
    this.ownerName,
  });

  final String id;
  final String ownerId;
  final String name;
  final String? phone;
  final String? cnic;
  final String? licenseNumber;
  final String? licenseExpiry;
  final String status;
  final bool isActive;
  final String? notes;
  final String? ownerName;

  factory Driver.fromJson(Map<String, dynamic> json) => Driver(
        id: json['id'].toString(),
        ownerId: json['owner_id'].toString(),
        name: json['name'] as String,
        phone: json['phone'] as String?,
        cnic: json['cnic'] as String?,
        licenseNumber: json['license_number'] as String?,
        licenseExpiry: json['license_expiry'] as String?,
        status: json['status'] as String? ?? 'AVAILABLE',
        isActive: json['is_active'] as bool? ?? true,
        notes: json['notes'] as String?,
        ownerName: json['owner_name'] as String?,
      );
}

class Material {
  Material({
    required this.id,
    required this.name,
    required this.royaltyType,
    required this.unit,
    required this.isActive,
    this.description,
    this.royaltyRate,
  });

  final String id;
  final String name;
  final String? description;
  final String royaltyType;
  final double? royaltyRate;
  final String unit;
  final bool isActive;

  factory Material.fromJson(Map<String, dynamic> json) => Material(
        id: json['id'].toString(),
        name: json['name'] as String,
        description: json['description'] as String?,
        royaltyType: json['royalty_type'] as String? ?? 'NONE',
        royaltyRate: (json['royalty_rate'] as num?)?.toDouble(),
        unit: json['unit'] as String? ?? 'ton',
        isActive: json['is_active'] as bool? ?? true,
      );
}

class Contract {
  Contract({
    required this.id,
    required this.contractNumber,
    required this.contractorId,
    required this.projectName,
    required this.status,
    this.addaId,
    this.materialId,
    this.supplierId,
    this.destination,
    this.requiredDumpers,
    this.farePerTrip,
    this.startDate,
    this.endDate,
    this.notes,
    this.contractorName,
    this.addaName,
    this.materialName,
  });

  final String id;
  final String contractNumber;
  final String contractorId;
  final String? addaId;
  final String projectName;
  final String? materialId;
  final String? supplierId;
  final String? destination;
  final int? requiredDumpers;
  final double? farePerTrip;
  final String? startDate;
  final String? endDate;
  final String status;
  final String? notes;
  final String? contractorName;
  final String? addaName;
  final String? materialName;

  factory Contract.fromJson(Map<String, dynamic> json) => Contract(
        id: json['id'].toString(),
        contractNumber: json['contract_number'] as String,
        contractorId: json['contractor_id'].toString(),
        addaId: json['adda_id']?.toString(),
        projectName: json['project_name'] as String,
        materialId: json['material_id']?.toString(),
        supplierId: json['supplier_id']?.toString(),
        destination: json['destination'] as String?,
        requiredDumpers: json['required_dumpers'] as int?,
        farePerTrip: (json['fare_per_trip'] as num?)?.toDouble(),
        startDate: json['start_date'] as String?,
        endDate: json['end_date'] as String?,
        status: json['status'] as String? ?? 'DRAFT',
        notes: json['notes'] as String?,
        contractorName: json['contractor_name'] as String?,
        addaName: json['adda_name'] as String?,
        materialName: json['material_name'] as String?,
      );
}

class SearchResultItem {
  SearchResultItem({
    required this.type,
    required this.id,
    required this.label,
    this.href,
  });

  final String type;
  final String id;
  final String label;
  final String? href;

  factory SearchResultItem.fromJson(Map<String, dynamic> json) => SearchResultItem(
        type: json['type'] as String,
        id: json['id'].toString(),
        label: json['label'] as String,
        href: json['href'] as String?,
      );
}

class ExportJob {
  ExportJob({this.jobId, required this.status, this.downloadUrl});

  final String? jobId;
  final String status;
  final String? downloadUrl;

  factory ExportJob.fromJson(Map<String, dynamic> json) => ExportJob(
        jobId: json['job_id'] as String?,
        status: json['status'] as String? ?? 'unknown',
        downloadUrl: json['download_url'] as String?,
      );
}

class BrandingSettings {
  BrandingSettings({required this.companyName, this.logoUrl});

  final String companyName;
  final String? logoUrl;

  factory BrandingSettings.fromJson(Map<String, dynamic> json) => BrandingSettings(
        companyName: json['company_name'] as String? ?? 'HDMC',
        logoUrl: json['logo_url'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'company_name': companyName,
        'logo_url': logoUrl,
      };
}

class MaterialSupplier {
  MaterialSupplier({
    required this.id,
    required this.name,
    required this.isActive,
    this.contactPerson,
    this.phone,
    this.email,
    this.address,
    this.notes,
  });

  final String id;
  final String name;
  final String? contactPerson;
  final String? phone;
  final String? email;
  final String? address;
  final String? notes;
  final bool isActive;

  factory MaterialSupplier.fromJson(Map<String, dynamic> json) => MaterialSupplier(
        id: json['id'].toString(),
        name: json['name'] as String,
        contactPerson: json['contact_person'] as String?,
        phone: json['phone'] as String?,
        email: json['email'] as String?,
        address: json['address'] as String?,
        notes: json['notes'] as String?,
        isActive: json['is_active'] as bool? ?? true,
      );
}

class DefaultSettings {
  DefaultSettings({
    required this.defaultCommissionType,
    required this.defaultRoyaltyPaidBy,
  });

  final String defaultCommissionType;
  final String defaultRoyaltyPaidBy;

  factory DefaultSettings.fromJson(Map<String, dynamic> json) => DefaultSettings(
        defaultCommissionType: json['default_commission_type'] as String? ?? 'FIXED_AMOUNT',
        defaultRoyaltyPaidBy: json['default_royalty_paid_by'] as String? ?? 'ADDA_MANAGER',
      );

  Map<String, dynamic> toJson() => {
        'default_commission_type': defaultCommissionType,
        'default_royalty_paid_by': defaultRoyaltyPaidBy,
      };
}
