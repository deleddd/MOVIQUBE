import SwiftUI

struct Editor: View {
    let api: API
    let path: String
    let item: Item?
    let rooms: [String: String]
    @Environment(\.dismiss) private var dismiss
    @StateObject private var activity = Activity()
    @State private var confirming = false
    @State private var name = ""
    @State private var quantity = "1"
    @State private var room = ""
    @State private var category = ""
    @State private var brand = ""
    @State private var model = ""
    @State private var condition = ""
    @State private var notes = ""

    func save() async {
        await activity.run {
            guard let count = Int(quantity), (1...999999).contains(count) else { return }
            var body: [String: Any] = ["name": name, "quantity": count]
            for (key, value) in ["room_id": room, "category": category, "brand": brand,
                                 "model": model, "condition": condition, "notes": notes] {
                if value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    body[key] = NSNull()
                } else {
                    body[key] = value
                }
            }
            if let item {
                body["version"] = item.version
                _ = try await api.request("items/" + item.id, "PATCH", body)
            } else {
                _ = try await api.request(path + "/items", "POST", body)
            }
            dismiss()
        }
    }

    var body: some View {
        NavigationStack {
            Form {
                Feedback(activity: activity)
                Section("Основное") {
                    TextField("Название", text: $name)
                    LabeledContent("Количество") {
                        TextField("1–999999", text: $quantity)
                            .keyboardType(.numberPad).multilineTextAlignment(.trailing)
                    }
                    Picker("Комната", selection: $room) {
                        Text("Без комнаты").tag("")
                        ForEach(rooms.keys.sorted(), id: \.self) { id in
                            Text(rooms[id] ?? "").tag(id)
                        }
                    }
                }
                Section("Подробности") {
                    TextField("Категория", text: $category)
                    TextField("Марка", text: $brand)
                    TextField("Модель", text: $model)
                    TextField("Состояние", text: $condition)
                    TextField("Заметки", text: $notes, axis: .vertical)
                }
                if let item {
                    Button("Удалить вещь", role: .destructive) { confirming = true }
                        .confirmationDialog("Удалить вещь?", isPresented: $confirming) {
                            Button("Удалить", role: .destructive) {
                                Task {
                                    await activity.run {
                                        let url = "items/" + item.id + "?version=" + String(item.version)
                                        _ = try await api.request(url, "DELETE")
                                        dismiss()
                                    }
                                }
                            }
                        }
                }
            }
            .navigationTitle(item == nil ? "Новая вещь" : "Карточка вещи")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Закрыть") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Сохранить") { Task { await save() } }
                        .disabled(name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ||
                                  !(1...999999).contains(Int(quantity) ?? 0))
                }
            }
            .disabled(activity.busy)
            .onAppear {
                guard let item else { return }
                name = item.name
                room = item.room_id ?? ""
                quantity = String(item.quantity)
                category = item.category ?? ""
                brand = item.brand ?? ""
                model = item.model ?? ""
                condition = item.condition ?? ""
                notes = item.notes ?? ""
            }
        }
        .interactiveDismissDisabled(activity.busy)
    }
}
