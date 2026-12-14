from app.services.references import cite_reply, find_references, load_references, read_saved_reply, reply_for_storage


def test_catalog_retains_all_supplied_links():
    references = load_references()
    assert len({ref.url for ref in references}) == 13
    assert all(ref.url.startswith("https://") for ref in references)
    assert all(ref.summary for ref in references if ref.title)
    unverified = find_references("What did IEEE document 11584661 find?")[0]
    assert unverified.title is None and unverified.summary is None


def test_chat_retrieves_references_for_a_relevant_question_and_follow_up():
    assert find_references("Which of my assignments are due tomorrow?") == []
    question = "Does tracking study sessions help with procrastination?"
    references = find_references(question)
    assert references[0].url == "https://eric.ed.gov/?id=EJ1465939&q=source"
    assert find_references("Can you cite that study?", question) == references
    assert len(find_references("What does research say about time management and academic stress?")) == 2


def test_citations_use_catalog_urls_and_survive_chat_storage():
    references = find_references("What did StudyTracker find?")
    reply, citations = cite_reply("The study found no significant difference [1][99].", references)
    assert reply == "The study found no significant difference [1]."
    assert [source.url for source in citations] == [references[0].url]
    assert read_saved_reply(reply_for_storage(reply, citations)) == (reply, citations)
    plain_message = "Previous reply without sources"
    assert read_saved_reply(plain_message) == (plain_message, [])
