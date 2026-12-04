/// The logged-in user (API_CONTRACT.md, 7.3).
class AppUser {
  const AppUser({
    required this.id,
    required this.fullName,
    required this.email,
    required this.phone,
  });

  factory AppUser.fromJson(Map<String, dynamic> json) => AppUser(
    id: json['id'] as String,
    fullName: json['fullName'] as String,
    email: json['email'] as String,
    phone: json['phone'] as String,
  );

  final String id;
  final String fullName;
  final String email;
  final String phone;

  String get firstName => fullName.trim().split(RegExp(r'\s+')).first;
}
