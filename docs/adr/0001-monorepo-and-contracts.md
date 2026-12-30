core-contracts (AccessContext, NormalizedDocument, content_hash, acl_hash):

    content_hash отвечает на вопрос «пересчитывать ли чанки и эмбеддинги?»

    acl_hash отвечает на вопрос «обновить ли права доступа без дорогого пересчёта векторов?»

    AccessContext фиксирует, кто спрашивает и в каких группах состоит — до того как мы дойдём до базы.

