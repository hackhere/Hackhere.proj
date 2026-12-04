/// Requirements for a new password, shown as a checklist while typing.
abstract final class PasswordRules {
  static const minLength = 8;

  static final rules = <(String, bool Function(String))>[
    ('At least $minLength characters', (p) => p.length >= minLength),
    ('A letter', (p) => p.contains(RegExp('[A-Za-z]'))),
    ('A number', (p) => p.contains(RegExp(r'\d'))),
  ];

  static bool isValid(String password) =>
      rules.every((rule) => rule.$2(password));
}
