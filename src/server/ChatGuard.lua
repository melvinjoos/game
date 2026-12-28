-- A teller knows the answer. So nobody in a running round may send or get ordinary chat.
local TextChatService = game:GetService("TextChatService")

local ChatGuard = {}

-- isInRound(userId) must answer at once, without waiting.
function ChatGuard.start(isInRound)
	local function mayDeliver(message, receiver)
		local sender = message.TextSource
		if not sender then
			return true -- a system message
		end
		return not isInRound(sender.UserId) and not (receiver and isInRound(receiver.UserId))
	end

	local function guard(object)
		if object:IsA("TextChannel") then
			object.ShouldDeliverCallback = mayDeliver
		end
	end

	TextChatService.DescendantAdded:Connect(guard)
	for _, object in ipairs(TextChatService:GetDescendants()) do
		guard(object)
	end
end

return ChatGuard
