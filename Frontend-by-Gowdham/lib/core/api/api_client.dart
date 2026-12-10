import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'api_config.dart';
import 'api_exception.dart';

/// Sends JSON requests to the backend. Every failure comes out as an
/// [ApiException], so pages handle one kind of error.
class ApiClient {
  ApiClient(
    this.baseUrl, {
    http.Client? client,
    this.token,
    this.onUnauthorized,
  }) : _http = client ?? http.Client();

  final String baseUrl;
  final http.Client _http;

  /// Returns the login token, if any, for the Authorization header.
  final String? Function()? token;

  /// Called when the backend rejects the token (401), so the app can forget
  /// the session and ask the user to log in again.
  final void Function()? onUnauthorized;

  Future<Map<String, dynamic>> get(
    String path, {
    Map<String, String> query = const {},
  }) => _send('GET', path, query: query);

  Future<Map<String, dynamic>> post(
    String path, [
    Object? body,
    Map<String, String> headers = const {},
  ]) => _send(
    'POST',
    path,
    body: body ?? const <String, dynamic>{},
    headers: headers,
  );

  Future<Map<String, dynamic>> put(String path) => _send('PUT', path);

  Future<Map<String, dynamic>> patch(String path, Object body) =>
      _send('PATCH', path, body: body);

  Future<Map<String, dynamic>> delete(String path) => _send('DELETE', path);

  Future<Map<String, dynamic>> _send(
    String method,
    String path, {
    Map<String, String> query = const {},
    Object? body,
    Map<String, String> headers = const {},
  }) async {
    final base = Uri.parse(baseUrl);
    final uri = base.replace(
      path: '${base.path.replaceAll(RegExp(r'/$'), '')}$path',
      queryParameters: query.isEmpty ? null : query,
    );
    final request = http.Request(method, uri)
      ..headers['Accept'] = 'application/json'
      ..headers.addAll(headers);
    final token = this.token?.call();
    if (token != null) request.headers['Authorization'] = 'Bearer $token';
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }

    final http.Response response;
    try {
      response = await http.Response.fromStream(
        await _http.send(request).timeout(ApiConfig.timeout),
      ).timeout(ApiConfig.timeout);
    } on TimeoutException {
      throw const ApiException(ApiException.timeout);
    } catch (error) {
      throw ApiException(ApiException.network, message: '$error');
    }

    final Object? json;
    try {
      json = response.body.isEmpty
          ? const <String, dynamic>{}
          : jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      throw ApiException(
        response.statusCode >= 400
            ? 'http_${response.statusCode}'
            : ApiException.badResponse,
        status: response.statusCode,
        requestId: response.headers['x-request-id'],
      );
    }

    if (response.statusCode >= 400) {
      if (response.statusCode == 401 && token != null) onUnauthorized?.call();
      throw ApiException.fromResponse(
        response.statusCode,
        json,
        requestId: response.headers['x-request-id'],
      );
    }
    if (json is! Map<String, dynamic>) {
      throw ApiException(ApiException.badResponse, status: response.statusCode);
    }
    return json;
  }
}

/// Reads a JSON response. A missing or wrongly typed field becomes an
/// [ApiException] instead of a crash.
T readJson<T>(T Function() read) {
  try {
    return read();
  } on ApiException {
    rethrow;
  } catch (error) {
    throw ApiException(ApiException.badResponse, message: '$error');
  }
}
