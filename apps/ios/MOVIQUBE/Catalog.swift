import SwiftUI

struct Catalog: View {
    let api: API
    let project: Place
    @State private var items: [Item] = []
    @State private var homes: [Place] = []
    @State private var rooms: [Place] = []
    @State private var query = ""
    @State private var filter = ""
    @State private var home = ""
    @State private var name = ""
    @State private var selected: Item?
    @State private var editing = false
    @State private var managing = false
    @StateObject private var activity = Activity()

    var path: String { "projects/" + project.id }
    var labels: [String: String] {
        var result: [String: String] = [:]
        for room in rooms {
            let house = homes.first { $0.id == room.home_id }
            result[room.id] = [house?.name, room.name].compactMap { $0 }.joined(separator: " · ")
        }
        return result
    }

    var results: [Item] {
        let names = labels
        return items.filter { item in
            let fields = [item.name, item.category, item.brand, item.model, names[item.room_id ?? ""]]
            return (filter.isEmpty || item.room_id == filter) &&
                (query.isEmpty || fields.compactMap { $0 }.contains { $0.localizedCaseInsensitiveContains(query) })
        }
    }

    func reload() async {
        await activity.run {
            homes = try await api.all(path + "/homes")
            rooms = try await api.all(path + "/rooms")
            items = try await api.all(path + "/items")
        }
    }

    var places: some View {
        DisclosureGroup("Дома и комнаты", isExpanded: $managing) {
            Picker("Добавить", selection: $home) {
                Text("Новый дом").tag("")
                ForEach(homes) { house in
                    Text("Комнату в " + house.name).tag(house.id)
                }
            }
            TextField(home.isEmpty ? "Название дома" : "Название комнаты", text: $name)
            Button("Добавить") {
                Task {
                    await activity.run {
                        let target = home.isEmpty ? path + "/homes" : "homes/" + home + "/rooms"
                        let data = try await api.request(target, "POST", ["name": name])
                        name = ""
                        if home.isEmpty {
                            let created = try JSONDecoder().decode(Place.self, from: data)
                            homes.append(created)
                            home = created.id
                        } else {
                            rooms.append(try JSONDecoder().decode(Place.self, from: data))
                        }
                    }
                }
            }.disabled(name.isEmpty)
        }
    }

    var body: some View {
        let names = labels
        let visible = results
        List {
            Feedback(activity: activity)
            if activity.error != nil { Button("Повторить") { Task { await reload() } } }
            places
            Picker("Комната", selection: $filter) {
                Text("Все").tag("")
                ForEach(rooms) { Text(names[$0.id] ?? $0.name).tag($0.id) }
            }
            Section("Вещи · " + String(visible.count)) {
                if visible.isEmpty && !activity.busy && activity.error == nil {
                    ContentUnavailableView(
                        items.isEmpty ? "Добавьте первую вещь" : "Ничего не найдено",
                        systemImage: "shippingbox",
                        description: Text(items.isEmpty ? "Нажмите плюс вверху." : "Измените запрос или комнату."))
                }
                ForEach(visible) { item in
                    Button {
                        selected = item
                        editing = true
                    } label: {
                        HStack {
                            VStack(alignment: .leading) {
                                Text(item.name).font(.headline)
                                Text(names[item.room_id ?? ""] ?? "Без комнаты")
                                    .font(.subheadline).foregroundStyle(.secondary)
                            }
                            Spacer()
                            Text("× " + String(item.quantity)).monospacedDigit()
                        }
                    }.buttonStyle(.plain)
                }
            }
        }
        .navigationTitle(project.name)
        .searchable(text: $query, prompt: "Название, марка, категория")
        .toolbar {
            Button("Добавить вещь", systemImage: "plus") {
                selected = nil
                editing = true
            }
        }
        .disabled(activity.busy)
        .task { await reload() }
        .refreshable { await reload() }
        .sheet(isPresented: $editing, onDismiss: { Task { await reload() } }) {
            Editor(api: api, path: path, item: selected, rooms: names)
        }
    }
}
