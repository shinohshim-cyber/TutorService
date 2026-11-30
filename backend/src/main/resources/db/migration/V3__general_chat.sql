CREATE TABLE chat.chat_rooms (
 id uuid PRIMARY KEY, relation_id uuid NOT NULL UNIQUE REFERENCES identity.teacher_student_relations(id),
 teacher_id uuid NOT NULL REFERENCES identity.users(id), student_id uuid NOT NULL REFERENCES identity.users(id),
 next_seq bigint NOT NULL DEFAULT 1 CHECK(next_seq>0), created_at timestamptz NOT NULL DEFAULT now(), CHECK(teacher_id<>student_id)
);
CREATE TABLE chat.chat_members (
 room_id uuid NOT NULL REFERENCES chat.chat_rooms(id), user_id uuid NOT NULL REFERENCES identity.users(id),
 last_read_seq bigint NOT NULL DEFAULT 0 CHECK(last_read_seq>=0), PRIMARY KEY(room_id,user_id)
);
CREATE TABLE chat.chat_messages (
 id uuid PRIMARY KEY, room_id uuid NOT NULL REFERENCES chat.chat_rooms(id), sender_id uuid NOT NULL,
 client_message_id uuid NOT NULL, request_hash char(64) NOT NULL, room_seq bigint NOT NULL CHECK(room_seq>0),
 reply_to_id uuid, body text NOT NULL CHECK(octet_length(body)<=8000 AND length(trim(body))>0), created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(room_id,sender_id,client_message_id), UNIQUE(room_id,room_seq), UNIQUE(room_id,id),
 FOREIGN KEY(room_id,sender_id) REFERENCES chat.chat_members(room_id,user_id),
 FOREIGN KEY(room_id,reply_to_id) REFERENCES chat.chat_messages(room_id,id)
);
CREATE TABLE common.outbox_events (
 id uuid PRIMARY KEY, room_id uuid NOT NULL REFERENCES chat.chat_rooms(id), message_id uuid REFERENCES chat.chat_messages(id),
 actor_id uuid NOT NULL REFERENCES identity.users(id), room_seq bigint NOT NULL,
 type varchar(30) NOT NULL CHECK(type IN ('CHAT_MESSAGE','CHAT_READ')),
 status varchar(16) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','PUBLISHING','SENT','DELIVERED')),
 lease_token uuid, lease_until timestamptz, available_at timestamptz NOT NULL DEFAULT now(), attempts integer NOT NULL DEFAULT 0,
 created_at timestamptz NOT NULL DEFAULT now(), published_at timestamptz
);
CREATE INDEX outbox_pending ON common.outbox_events(available_at,id) WHERE status<>'DELIVERED';
CREATE TABLE common.processed_events (consumer varchar(50) NOT NULL,event_id uuid NOT NULL REFERENCES common.outbox_events(id),processed_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(consumer,event_id));
CREATE TABLE common.notifications (
 id uuid PRIMARY KEY, recipient_id uuid NOT NULL REFERENCES identity.users(id), source_event_id uuid NOT NULL REFERENCES common.outbox_events(id),
 room_id uuid NOT NULL REFERENCES chat.chat_rooms(id), message_id uuid NOT NULL REFERENCES chat.chat_messages(id),
 type varchar(30) NOT NULL DEFAULT 'CHAT_MESSAGE', read_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(recipient_id,source_event_id)
);
CREATE INDEX notification_recipient ON common.notifications(recipient_id,id);
