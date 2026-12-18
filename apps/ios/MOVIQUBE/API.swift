import Foundation

struct Place: Decodable, Identifiable {
    let id: String
    let name: String
    let home_id: String?
}

struct Item: Decodable, Identifiable {
    let id: String
    let name: String
    let quantity: Int
    let version: Int
    let category, brand, model, condition, notes, room_id: String?
}

struct Session: Decodable { let access_token: String }

struct API {
    let token: String
    private let base = URL(string: "http://localhost:8000/api/v1")!
    private static let session = URLSession(configuration: .ephemeral)

    func request(_ path: String, _ method: String = "GET",
                 _ body: [String: Any]? = nil) async throws -> Data {
        guard let url = URL(string: base.absoluteString + "/" + path) else {
            throw URLError(.badURL)
        }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData)
        request.httpMethod = method
        if !token.isEmpty {
            request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        }
        if let body {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, response) = try await Self.session.data(for: request)
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(code) else {
            let messages = [
                401: "Проверьте логин и пароль или войдите заново.",
                404: "Запись недоступна. Обновите список.",
                409: token.isEmpty ? "Логин занят." : "Запись изменилась. Закройте форму и обновите список.",
                422: "Проверьте заполнение полей и длину текста."
            ]
            throw NSError(domain: "MOVIQUBE", code: code, userInfo: [
                NSLocalizedDescriptionKey: messages[code] ?? "Сервер недоступен. Повторите позже."
            ])
        }
        return data
    }

    func all<T: Decodable>(_ path: String) async throws -> [T] {
        var result: [T] = []
        while true {
            let data = try await request(path + "?offset=" + String(result.count))
            let page = try JSONDecoder().decode([T].self, from: data)
            result += page
            if page.count < 100 { return result }
        }
    }
}
