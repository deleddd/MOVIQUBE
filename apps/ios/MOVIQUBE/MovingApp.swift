import SwiftUI

@MainActor
final class Activity: ObservableObject {
    @Published var busy = false
    @Published var error: String?

    func run(_ action: () async throws -> Void) async {
        guard !busy else { return }
        busy = true
        error = nil
        defer { busy = false }
        do { try await action() }
        catch is CancellationError {}
        catch { self.error = error.localizedDescription }
    }
}

struct Feedback: View {
    @ObservedObject var activity: Activity
    var body: some View {
        if activity.busy { ProgressView() }
        if let message = activity.error { Text(message).foregroundStyle(.red) }
    }
}

@main
struct MovingApp: App {
    @State private var token = ""
    var body: some Scene {
        WindowGroup {
            NavigationStack {
                if token.isEmpty {
                    Login(token: $token)
                } else {
                    Projects(api: API(token: token)) { token = "" }
                }
            }
            .id(token)
            .tint(.indigo)
        }
    }
}

struct Login: View {
    @Binding var token: String
    @State private var username = ""
    @State private var password = ""
    @State private var register = false
    @StateObject private var activity = Activity()

    var body: some View {
        Form {
            Picker("Доступ", selection: $register) {
                Text("Вход").tag(false)
                Text("Регистрация").tag(true)
            }.pickerStyle(.segmented)
            Section {
                TextField("Логин", text: $username)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                SecureField("Пароль", text: $password)
            } footer: {
                Text("Логин от 3 до 64 символов (латиница, цифры, _ . -). Пароль от 12 до 128 символов.")
            }
            Button(register ? "Создать аккаунт" : "Войти") {
                Task {
                    await activity.run {
                        let data = try await API(token: "").request(
                            register ? "auth/register" : "auth/login", "POST",
                            ["username": username, "password": password])
                        token = try JSONDecoder().decode(Session.self, from: data).access_token
                    }
                }
            }
            Feedback(activity: activity)
        }
        .disabled(activity.busy)
        .navigationTitle("MOVIQUBE")
    }
}

struct Projects: View {
    let api: API
    let logout: () -> Void
    @State private var projects: [Place] = []
    @State private var name = ""
    @StateObject private var activity = Activity()

    func load() async throws { projects = try await api.all("projects") }

    var body: some View {
        List {
            Feedback(activity: activity)
            Section("Новый переезд") {
                TextField("Название проекта", text: $name)
                Button("Создать") {
                    Task {
                        await activity.run {
                            _ = try await api.request("projects", "POST", ["name": name])
                            name = ""
                            try await load()
                        }
                    }
                }.disabled(name.isEmpty)
            }
            Section("Мои проекты") {
                if projects.isEmpty && !activity.busy { Text("Добавьте первый проект") }
                ForEach(projects) { project in
                    NavigationLink(project.name) { Catalog(api: api, project: project) }
                }
            }
        }
        .navigationTitle("Переезды")
        .toolbar {
            Button("Выйти") {
                Task {
                    _ = try? await api.request("auth/logout", "POST")
                    logout()
                }
            }
        }
        .disabled(activity.busy)
        .task { await activity.run(load) }
        .refreshable { await activity.run(load) }
    }
}
